"""UAT seed data (idempotent).

Creates a Construction vertical with a Submitter and an Approver role, two
2FA-enabled users (alice=submitter, bob=approver), a serial approval rule
requiring the Approver, plus a second vertical (Realty) with its own expense to
prove tenant isolation.
"""

import os

import django

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
django.setup()

import datetime
from decimal import Decimal

from django_otp.plugins.otp_totp.models import TOTPDevice

from accounting.models import Expense
from approvals.models import ApprovalRule, ApprovalStep, DocumentType
from core.models import (
    Business,
    Permission,
    Role,
    User,
    UserVerticalRole,
    Vertical,
    set_current_vertical,
)

PASSWORD = os.environ.get("UAT_PASSWORD")
if not PASSWORD:
    raise RuntimeError(
        "Set UAT_PASSWORD to a temporary non-production password before running this seed."
    )

# --- verticals -------------------------------------------------------------
business, _ = Business.objects.get_or_create(
    code="MOR", defaults={"name": "MOR Group", "slug": "mor-group"}
)
con, _ = Vertical.objects.get_or_create(
    business=business,
    slug="construction",
    defaults={"name": "Construction", "code": "CON"},
)
rty, _ = Vertical.objects.get_or_create(
    business=business,
    slug="realty",
    defaults={"name": "Realty", "code": "RTY"},
)

# Bind the tenant context so VerticalManager scopes reads/creates to CON.
set_current_vertical(con)

# --- permission catalogue --------------------------------------------------
PERM_DEFS = [
    ("expense.view", "View Expense"),
    ("expense.create", "Create Expense"),
    ("expense.submit", "Submit Expense"),
    ("expense.approve", "Approve Expense"),
    ("expense.reject", "Reject Expense"),
    ("bill.view", "View Bill"),
    ("bill.create", "Create Bill"),
    ("bill.submit", "Submit Bill"),
    ("bill.approve", "Approve Bill"),
    ("bill.reject", "Reject Bill"),
]
perms = {}
for code, name in PERM_DEFS:
    perms[code], _ = Permission.objects.get_or_create(
        codename=code, defaults={"name": name, "module": "accounting"}
    )

# --- roles -----------------------------------------------------------------
submitter, _ = Role.objects.get_or_create(vertical=con, name="Submitter")
submitter.permissions.set(
    [
        perms["expense.view"], perms["expense.create"], perms["expense.submit"],
        perms["bill.view"], perms["bill.create"], perms["bill.submit"],
    ]
)
approver, _ = Role.objects.get_or_create(vertical=con, name="Approver")
approver.permissions.set(
    [
        perms["expense.view"], perms["expense.approve"], perms["expense.reject"],
        perms["bill.view"], perms["bill.approve"], perms["bill.reject"],
    ]
)


def make_user(email, role):
    user, _ = User.objects.get_or_create(email=email)
    user.set_password(PASSWORD)
    user.is_2fa_enabled = True
    user.save()
    UserVerticalRole.objects.get_or_create(vertical=con, user=user, role=role)
    device, _ = TOTPDevice.objects.get_or_create(
        user=user, name="uat", defaults={"confirmed": True}
    )
    if not device.confirmed:
        device.confirmed = True
        device.save()
    return user


alice = make_user("alice@example.com", submitter)   # can create/submit
bob = make_user("bob@example.com", approver)         # can approve/reject

# --- approval rule: all expenses need one Approver (serial) ----------------
rule, _ = ApprovalRule.objects.get_or_create(
    vertical=con,
    name="All expenses",
    document_type=DocumentType.EXPENSE,
    defaults={
        "routing_type": ApprovalRule.RoutingType.SERIAL,
        "min_amount": Decimal("0"),
    },
)
ApprovalStep.objects.get_or_create(
    vertical=con, rule=rule, order=1, role=approver, defaults={"is_mandatory": True}
)

bill_rule, _ = ApprovalRule.objects.get_or_create(
    vertical=con,
    name="All bills",
    document_type=DocumentType.BILL,
    defaults={
        "routing_type": ApprovalRule.RoutingType.SERIAL,
        "min_amount": Decimal("0"),
    },
)
ApprovalStep.objects.get_or_create(
    vertical=con,
    rule=bill_rule,
    order=1,
    role=approver,
    defaults={"is_mandatory": True},
)

# --- tenant-isolation fixture: an expense in the OTHER vertical ------------
foreign, _ = Expense.objects.get_or_create(
    vertical=rty,
    title="RTY-only expense",
    defaults={
        "created_by": alice,
        "amount": Decimal("500.00"),
        "expense_date": datetime.date(2026, 7, 1),
    },
)

print(
    "SEED_OK",
    "con=%s rty=%s alice=%s bob=%s foreign_expense=%s"
    % (con.id, rty.id, alice.id, bob.id, foreign.id),
)
