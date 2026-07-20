"""Create a repeatable, realistic MOR showcase dataset."""

from __future__ import annotations

import datetime
import os
from dataclasses import dataclass
from decimal import Decimal
from io import BytesIO

from django.conf import settings
from django.core.files.base import ContentFile
from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone
from pypdf import PdfReader, PdfWriter
from pypdf.errors import PdfReadError

from accounting.models import Bill, DocumentAttachment, Expense
from approvals.models import (
    ApprovalRule,
    ApprovalStep,
    ApprovalWorkflowAudit,
    DocumentSequence,
    DocumentType,
    WorkflowStatus,
)
from approvals.services import ApprovalEngine
from core.models import Business, Permission, Role, User, UserVerticalRole, Vertical


@dataclass(frozen=True)
class DemoDocument:
    kind: str
    vertical_code: str
    name: str
    amount: str
    state: str
    approvals: int = 0
    days_ago: int = 0
    attachment: bool = False


DOCUMENTS = (
    DemoDocument("expense", "CON", "Site travel and lodging", "8500.00", "draft"),
    DemoDocument("expense", "CON", "Safety equipment reimbursement", "18000.00", "pending", attachment=True),
    DemoDocument("expense", "CON", "Monthly equipment rental", "120000.00", "approved", approvals=2),
    DemoDocument("expense", "CON", "Duplicate fuel claim", "12500.00", "rejected"),
    DemoDocument("bill", "CON", "Metro Cement Supply", "80000.00", "pending", days_ago=4, attachment=True),
    DemoDocument("bill", "CON", "Eastern Structural Steel", "475000.00", "pending", approvals=1),
    DemoDocument("bill", "CON", "Apex Electrical Contractors", "720000.00", "approved", approvals=3),
    DemoDocument("bill", "CON", "Summit Crane Services", "95000.00", "approved", approvals=2),
    DemoDocument("expense", "RTY", "Property inspection travel", "7000.00", "draft"),
    DemoDocument("expense", "RTY", "Emergency plumbing callout", "22000.00", "pending", attachment=True),
    DemoDocument("expense", "RTY", "Landscaping supplies", "72000.00", "approved", approvals=2),
    DemoDocument("expense", "RTY", "Unapproved lobby furnishings", "180000.00", "rejected"),
    DemoDocument("bill", "RTY", "City Elevator Maintenance", "96000.00", "pending", approvals=1),
    DemoDocument("bill", "RTY", "Metro Utility Board", "38000.00", "approved", approvals=1),
    DemoDocument("bill", "RTY", "Guardian Property Insurance", "310000.00", "approved", approvals=3),
    DemoDocument("bill", "RTY", "Municipal Property Tax", "240000.00", "pending", days_ago=7, attachment=True),
)


class Command(BaseCommand):
    help = "Seed an idempotent Construction + Realty showcase dataset."

    def handle(self, *args, **options):
        if not settings.DEMO_DATA_ENABLED:
            raise CommandError(
                "Demo data is disabled. Set DEMO_DATA_ENABLED=true only in a dedicated demo/UAT environment."
            )
        password = os.environ.get("DEMO_USER_PASSWORD") or (
            os.environ.get("UAT_PASSWORD") if settings.DEBUG else None
        )
        if not password or password.startswith("replace-"):
            raise CommandError("Set DEMO_USER_PASSWORD to a non-placeholder value first.")

        business = self._business()
        verticals = self._verticals(business)
        permissions = self._permissions()
        roles = self._roles(verticals, permissions)
        users = self._users(password, verticals, roles)
        self._rules(verticals, roles)
        seeded = self._documents(verticals, users, roles)

        self.stdout.write(self.style.SUCCESS(f"Demo dataset ready: {seeded} financial documents."))
        self.stdout.write("Admin: /admin/")
        self.stdout.write("App users can switch only among their assigned verticals.")

    def _business(self):
        business, _ = Business.objects.update_or_create(
            code="MOR",
            defaults={"name": "MOR Group", "slug": "mor-group", "is_active": True},
        )
        return business

    def _verticals(self, business):
        result = {}
        for name, slug, code in (
            ("Construction", "construction", "CON"),
            ("Realty", "realty", "RTY"),
        ):
            vertical, _ = Vertical.objects.update_or_create(
                business=business,
                code=code,
                defaults={"name": name, "slug": slug, "is_active": True},
            )
            result[code] = vertical
        return result

    def _permissions(self):
        result = {}
        for document in ("expense", "bill"):
            for action in ("view", "create", "edit", "delete", "submit", "approve", "reject"):
                code = f"{document}.{action}"
                permission, _ = Permission.objects.update_or_create(
                    codename=code,
                    defaults={
                        "name": f"{action.title()} {document.title()}",
                        "module": "accounting",
                    },
                )
                result[code] = permission
        return result

    def _roles(self, verticals, permissions):
        definitions = {
            "CON": ("Submitter", "Project Manager", "Finance Approver", "CFO"),
            "RTY": ("Submitter", "Property Manager", "Finance Approver", "CFO"),
        }
        roles = {}
        submit_codes = [
            permissions[f"{doc}.{action}"]
            for doc in ("expense", "bill")
            for action in ("view", "create", "edit", "submit")
        ]
        approve_codes = [
            permissions[f"{doc}.{action}"]
            for doc in ("expense", "bill")
            for action in ("view", "approve", "reject")
        ]
        for code, names in definitions.items():
            vertical = verticals[code]
            for name in names:
                role, _ = Role.global_objects.update_or_create(
                    vertical=vertical,
                    name=name,
                    defaults={"is_system": True, "description": "Seeded MOR demo role"},
                )
                role.permissions.set(submit_codes if name == "Submitter" else approve_codes)
                roles[(code, name)] = role
        return roles

    def _users(self, password, verticals, roles):
        definitions = {
            "admin@mor.demo": ("MOR", "Administrator", True),
            "requester@mor.demo": ("Asha", "Requester", False),
            "pm@mor.demo": ("Rohan", "Project Manager", False),
            "property@mor.demo": ("Maya", "Property Manager", False),
            "finance@mor.demo": ("Neha", "Finance", False),
            "cfo@mor.demo": ("Arjun", "CFO", False),
        }
        users = {}
        for email, (first, last, is_admin) in definitions.items():
            user, _ = User.objects.get_or_create(email=email)
            user.first_name = first
            user.last_name = last
            user.is_active = True
            user.is_staff = is_admin
            user.is_superuser = is_admin
            # Showcase accounts use password-only login so presentations can
            # focus on the ERP workflow. Production users may still enable 2FA.
            user.is_2fa_enabled = False
            user.is_2fa_enforced = False
            user.two_factor_confirmed_at = None
            user.set_password(password)
            user.save()
            users[email] = user

        assignments = (
            ("requester@mor.demo", "CON", "Submitter"),
            ("pm@mor.demo", "CON", "Project Manager"),
            ("property@mor.demo", "RTY", "Submitter"),
            ("property@mor.demo", "RTY", "Property Manager"),
            ("finance@mor.demo", "CON", "Finance Approver"),
            ("finance@mor.demo", "RTY", "Finance Approver"),
            ("cfo@mor.demo", "CON", "CFO"),
            ("cfo@mor.demo", "RTY", "CFO"),
        )
        for email, code, role_name in assignments:
            UserVerticalRole.global_objects.update_or_create(
                vertical=verticals[code],
                user=users[email],
                role=roles[(code, role_name)],
                defaults={"is_active": True},
            )
        return users

    def _rules(self, verticals, roles):
        configurations = {
            "CON": (
                ("Low value", "0", "25000", ("Project Manager",)),
                ("Standard value", "25000", "500000", ("Project Manager", "Finance Approver")),
                ("High value", "500000", None, ("Project Manager", "Finance Approver", "CFO")),
            ),
            "RTY": (
                ("Low value", "0", "50000", ("Property Manager",)),
                ("Standard value", "50000", "250000", ("Property Manager", "Finance Approver")),
                ("High value", "250000", None, ("Property Manager", "Finance Approver", "CFO")),
            ),
        }
        for code, bands in configurations.items():
            vertical = verticals[code]
            for document_type in (DocumentType.EXPENSE, DocumentType.BILL):
                for label, floor, ceiling, step_roles in bands:
                    rule, _ = ApprovalRule.global_objects.update_or_create(
                        vertical=vertical,
                        name=f"Demo {label} {document_type}",
                        document_type=document_type,
                        defaults={
                            "routing_type": ApprovalRule.RoutingType.SERIAL,
                            "min_amount": Decimal(floor),
                            "max_amount": Decimal(ceiling) if ceiling else None,
                            "priority": 100,
                            "is_active": True,
                        },
                    )
                    expected_ids = []
                    for order, role_name in enumerate(step_roles, start=1):
                        step, _ = ApprovalStep.global_objects.update_or_create(
                            vertical=vertical,
                            rule=rule,
                            order=order,
                            role=roles[(code, role_name)],
                            defaults={"is_mandatory": True},
                        )
                        expected_ids.append(step.pk)
                    ApprovalStep.global_objects.filter(vertical=vertical, rule=rule).exclude(
                        pk__in=expected_ids
                    ).delete()

    def _documents(self, verticals, users, roles):
        creators = {"CON": users["requester@mor.demo"], "RTY": users["property@mor.demo"]}
        approvers = {
            "CON": [users["pm@mor.demo"], users["finance@mor.demo"], users["cfo@mor.demo"]],
            "RTY": [users["property@mor.demo"], users["finance@mor.demo"], users["cfo@mor.demo"]],
        }
        today = timezone.localdate()
        for index, scenario in enumerate(DOCUMENTS, start=1):
            vertical = verticals[scenario.vertical_code]
            creator = creators[scenario.vertical_code]
            if scenario.kind == "expense":
                document, _ = Expense.global_objects.get_or_create(
                    vertical=vertical,
                    title=scenario.name,
                    defaults={
                        "created_by": creator,
                        "amount": Decimal(scenario.amount),
                        "expense_date": today - datetime.timedelta(days=max(scenario.days_ago, index)),
                        "vendor": scenario.name.split()[0] + " Demo Vendor",
                        "category": "project" if scenario.vertical_code == "CON" else "property",
                        "description": "MOR showcase scenario",
                    },
                )
            else:
                reference = f"DEMO-{scenario.vertical_code}-{index:03d}"
                document, _ = Bill.global_objects.get_or_create(
                    vertical=vertical,
                    reference=reference,
                    defaults={
                        "created_by": creator,
                        "vendor_name": scenario.name,
                        "amount": Decimal(scenario.amount),
                        "bill_date": today - datetime.timedelta(days=max(scenario.days_ago, index)),
                        "due_date": today + datetime.timedelta(days=14 - scenario.days_ago),
                    },
                )
            if scenario.attachment:
                self._attachment(document, creator)
            self._advance(document, scenario, approvers[scenario.vertical_code])
        return len(DOCUMENTS)

    def _attachment(self, document, uploader):
        parent_field = "expense" if isinstance(document, Expense) else "bill"
        attachment = DocumentAttachment.global_objects.filter(
            vertical=document.vertical, **{parent_field: document}
        ).first()
        if attachment is not None:
            try:
                with attachment.file.open("rb") as source:
                    PdfReader(source).pages[0]
                return
            except (PdfReadError, IndexError):
                # Earlier demo seeds wrote placeholder bytes that looked like
                # a PDF by extension but could not be opened by a PDF reader.
                attachment.file.delete(save=False)

        stream = BytesIO()
        writer = PdfWriter()
        writer.add_blank_page(width=612, height=792)
        writer.add_metadata({"/Title": f"{document.vertical.code} demo source document"})
        writer.write(stream)
        content = ContentFile(stream.getvalue(), name="demo-source.pdf")
        if attachment is None:
            DocumentAttachment.global_objects.create(
                vertical=document.vertical,
                uploaded_by=uploader,
                original_name=f"{document.vertical.code.lower()}-demo-source.pdf",
                content_type="application/pdf",
                file=content,
                **{parent_field: document},
            )
        else:
            attachment.file.save("demo-source.pdf", content, save=False)
            attachment.content_type = "application/pdf"
            attachment.save(update_fields=["file", "content_type", "updated_at"])

    def _advance(self, document, scenario, approvers):
        engine = ApprovalEngine(vertical=document.vertical)
        if scenario.state != "draft" and document.status == WorkflowStatus.DRAFT:
            if not document.document_number:
                document.document_number = DocumentSequence.next_number(
                    vertical=document.vertical,
                    document_type=document.document_type,
                )
            document.submitted_at = timezone.now()
            document.save(update_fields=["document_number", "submitted_at", "updated_at"])
            engine.start_workflow(document, document.created_by)

        document.refresh_from_db()
        if document.status == WorkflowStatus.PENDING:
            self._sync_pending_rule(engine, document)
            document.refresh_from_db()
        if scenario.state == "rejected" and document.status == WorkflowStatus.PENDING:
            actor = self._eligible_actor(engine, document, approvers)
            engine.reject(document, actor, comment="Rejected in the MOR showcase: outside policy or duplicate documentation.")
        elif scenario.state == "approved":
            while document.status == WorkflowStatus.PENDING:
                actor = self._eligible_actor(engine, document, approvers)
                engine.approve(document, actor, comment="Approved for the MOR showcase.")
                document.refresh_from_db()
        elif scenario.state == "pending":
            already = ApprovalWorkflowAudit.global_objects.filter(
                vertical=document.vertical,
                document_type=document.document_type,
                object_id=document.pk,
                action=ApprovalWorkflowAudit.Action.APPROVE,
            ).count()
            for _ in range(max(0, scenario.approvals - already)):
                if document.status != WorkflowStatus.PENDING:
                    break
                actor = self._eligible_actor(engine, document, approvers)
                engine.approve(document, actor, comment="First-stage demo approval completed.")
                document.refresh_from_db()

        if scenario.days_ago and document.status == WorkflowStatus.PENDING:
            submitted_at = timezone.now() - datetime.timedelta(days=scenario.days_ago)
            document.__class__.global_objects.filter(pk=document.pk).update(submitted_at=submitted_at)

    @staticmethod
    def _eligible_actor(engine, document, approvers):
        for actor in approvers:
            if engine.can_user_act(actor, document):
                return actor
        raise CommandError(f"No seeded approver can act on {document}.")

    @staticmethod
    def _sync_pending_rule(engine, document):
        """Move a reused demo document onto the current seeded route.

        Demo databases can outlive approval-rule edits. A pending document may
        therefore still reference an obsolete role that no seeded persona
        holds. Rebinding only pending demo records keeps reruns deterministic
        while preserving their immutable historical audit entries.
        """
        expected_rule = engine.find_matching_rule(document.document_type, document.amount)
        if expected_rule is None or document.approval_rule_id == expected_rule.pk:
            return
        document.approval_rule = expected_rule
        document.save(update_fields=["approval_rule", "updated_at"])
        pending = engine.pending_steps(document)
        document.current_step_order = pending[0].order if pending else None
        document.save(update_fields=["current_step_order", "updated_at"])
