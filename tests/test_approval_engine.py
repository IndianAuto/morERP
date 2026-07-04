"""Tests for the ApprovalEngine: serial/parallel routing, actions, audit."""

import datetime
from decimal import Decimal

import pytest

from accounting.models import Expense
from approvals.models import (
    ApprovalRule,
    ApprovalStep,
    ApprovalWorkflowAudit,
    WorkflowStatus,
)
from approvals.services import (
    ApprovalEngine,
    InvalidTransitionError,
    NotEligibleError,
)
from core.models import Role, User, UserVerticalRole

pytestmark = pytest.mark.django_db


# --- helpers --------------------------------------------------------------
def make_role(vertical, name):
    return Role.objects.create(vertical=vertical, name=name)


def make_user(email, vertical, role):
    user = User.objects.create_user(email=email, password="x")
    UserVerticalRole.objects.create(vertical=vertical, user=user, role=role)
    return user


def make_expense(vertical, creator, amount="100.00"):
    return Expense.objects.create(
        vertical=vertical,
        created_by=creator,
        amount=Decimal(amount),
        title="Lunch",
        expense_date=datetime.date(2026, 7, 1),
    )


def make_rule(vertical, routing, steps):
    """steps = list of (order, role, is_mandatory)."""
    rule = ApprovalRule.objects.create(
        vertical=vertical,
        name=f"{routing} rule",
        document_type=Expense.DOCUMENT_TYPE,
        routing_type=routing,
        min_amount=Decimal("0"),
        max_amount=None,
    )
    for order, role, mandatory in steps:
        ApprovalStep.objects.create(
            vertical=vertical, rule=rule, order=order, role=role, is_mandatory=mandatory
        )
    return rule


# --- no matching rule -----------------------------------------------------
def test_submit_with_no_matching_rule_auto_approves(vertical):
    creator = make_user("c@x.com", vertical, make_role(vertical, "Staff"))
    exp = make_expense(vertical, creator)
    engine = ApprovalEngine(vertical=vertical)

    decision = engine.start_workflow(exp, creator)

    assert decision.status == WorkflowStatus.APPROVED
    assert decision.is_complete is True
    assert exp.status == WorkflowStatus.APPROVED


# --- serial routing -------------------------------------------------------
def test_serial_requires_ordered_approvals(vertical):
    role1 = make_role(vertical, "Manager")
    role2 = make_role(vertical, "Finance")
    creator = make_user("c@x.com", vertical, role1)
    approver2 = make_user("fin@x.com", vertical, role2)

    make_rule(vertical, ApprovalRule.RoutingType.SERIAL,
              [(1, role1, True), (2, role2, True)])
    exp = make_expense(vertical, creator)
    engine = ApprovalEngine(vertical=vertical)
    engine.start_workflow(exp, creator)

    assert exp.status == WorkflowStatus.PENDING
    assert exp.current_step_order == 1

    # Finance cannot approve before the Manager (step 1 is pending).
    with pytest.raises(NotEligibleError):
        engine.approve(exp, approver2)

    # Manager approves step 1 -> advances to step 2, still pending.
    engine.approve(exp, creator)
    assert exp.status == WorkflowStatus.PENDING
    assert exp.current_step_order == 2

    # Finance approves step 2 -> complete.
    engine.approve(exp, approver2)
    assert exp.status == WorkflowStatus.APPROVED


# --- parallel routing -----------------------------------------------------
def test_parallel_all_steps_must_approve_any_order(vertical):
    role1 = make_role(vertical, "Legal")
    role2 = make_role(vertical, "Finance")
    creator = make_user("c@x.com", vertical, make_role(vertical, "Staff"))
    legal = make_user("legal@x.com", vertical, role1)
    finance = make_user("fin@x.com", vertical, role2)

    make_rule(vertical, ApprovalRule.RoutingType.PARALLEL,
              [(1, role1, True), (2, role2, True)])
    exp = make_expense(vertical, creator)
    engine = ApprovalEngine(vertical=vertical)
    engine.start_workflow(exp, creator)

    # Finance approves first (out of order is fine in parallel).
    engine.approve(exp, finance)
    assert exp.status == WorkflowStatus.PENDING

    engine.approve(exp, legal)
    assert exp.status == WorkflowStatus.APPROVED


# --- rejection ------------------------------------------------------------
def test_reject_terminates_workflow(vertical):
    role1 = make_role(vertical, "Manager")
    creator = make_user("c@x.com", vertical, role1)
    make_rule(vertical, ApprovalRule.RoutingType.SERIAL, [(1, role1, True)])
    exp = make_expense(vertical, creator)
    engine = ApprovalEngine(vertical=vertical)
    engine.start_workflow(exp, creator)

    engine.reject(exp, creator, comment="Over budget")
    assert exp.status == WorkflowStatus.REJECTED
    with pytest.raises(InvalidTransitionError):
        engine.approve(exp, creator)


# --- audit ----------------------------------------------------------------
def test_actions_write_immutable_audit_rows(vertical):
    role1 = make_role(vertical, "Manager")
    creator = make_user("c@x.com", vertical, role1)
    make_rule(vertical, ApprovalRule.RoutingType.SERIAL, [(1, role1, True)])
    exp = make_expense(vertical, creator)
    engine = ApprovalEngine(vertical=vertical)
    engine.start_workflow(exp, creator)  # SUBMIT
    engine.approve(exp, creator)         # APPROVE

    rows = ApprovalWorkflowAudit.objects.for_vertical(vertical).filter(
        document_type=Expense.DOCUMENT_TYPE, object_id=exp.id
    )
    actions = set(rows.values_list("action", flat=True))
    assert actions == {
        ApprovalWorkflowAudit.Action.SUBMIT,
        ApprovalWorkflowAudit.Action.APPROVE,
    }

    # Immutability: existing rows cannot be updated or deleted.
    row = rows.first()
    with pytest.raises(ValueError):
        row.save()
    with pytest.raises(ValueError):
        row.delete()
