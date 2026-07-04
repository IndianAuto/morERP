"""UAT driver — exercises the LIVE API over HTTP and prints PASS/FAIL.

Assumes the seed script has run and `python manage.py runserver` is live on
127.0.0.1:8000. Reads TOTP secrets from the DB (via Django) to generate valid
2FA codes, then drives the full login -> 2FA -> expense -> approval journey.
"""

import base64
import json
import os
import urllib.error
import urllib.request

import django

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
django.setup()

from django_otp.oath import TOTP
from django_otp.plugins.otp_totp.models import TOTPDevice

from accounting.models import Expense
from core.models import User

BASE = "http://127.0.0.1:8000"

results = []


def check(name, ok, detail=""):
    results.append((name, ok, detail))
    print(f"[{'PASS' if ok else 'FAIL'}] {name}" + (f" — {detail}" if detail else ""))


def http(method, path, body=None, token=None):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(BASE + path, data=data, method=method)
    req.add_header("Content-Type", "application/json")
    if token:
        req.add_header("Authorization", f"Bearer {token}")
    try:
        with urllib.request.urlopen(req) as resp:
            payload = resp.read().decode()
            return resp.status, json.loads(payload) if payload else {}
    except urllib.error.HTTPError as e:
        payload = e.read().decode()
        try:
            return e.code, json.loads(payload) if payload else {}
        except json.JSONDecodeError:
            return e.code, {"raw": payload}


def totp_code(email):
    user = User.objects.get(email=email)
    dev = TOTPDevice.objects.filter(user=user, confirmed=True).first()
    t = TOTP(dev.bin_key, dev.step, dev.t0, dev.digits, dev.drift)
    return f"{t.token():06d}"


def decode_claims(access):
    part = access.split(".")[1]
    part += "=" * (-len(part) % 4)
    return json.loads(base64.urlsafe_b64decode(part))


def login_2fa(email):
    status, body = http("POST", "/api/auth/login/", {"email": email, "password": "UATpass!123"})
    assert status == 200 and body.get("requires_2fa"), (status, body)
    temp = body["temp_token"]
    status, body = http(
        "POST", "/api/auth/2fa/verify/", {"temp_token": temp, "otp_code": totp_code(email)}
    )
    assert status == 200, (status, body)
    return body["access"]


print("=" * 70)
print("MoR ERP — Full-stack UAT (live API)")
print("=" * 70)

# UAT-1: login step 1 returns temp token + flag, NOT a JWT
s, b = http("POST", "/api/auth/login/", {"email": "alice@example.com", "password": "UATpass!123"})
check(
    "UAT-1 Login returns temp_token + requires_2fa (no JWT)",
    s == 200 and b.get("requires_2fa") is True and "temp_token" in b and "access" not in b,
    f"status={s}",
)
temp_token = b.get("temp_token")

# UAT-2: wrong password rejected
s, b = http("POST", "/api/auth/login/", {"email": "alice@example.com", "password": "nope"})
check("UAT-2 Wrong password rejected", s == 400, f"status={s}")

# UAT-3: 2FA verify returns JWT with custom claims
s, b = http("POST", "/api/auth/2fa/verify/", {"temp_token": temp_token, "otp_code": totp_code("alice@example.com")})
alice_access = b.get("access")
claims = decode_claims(alice_access) if alice_access else {}
check(
    "UAT-3 2FA verify returns JWT with claims (roles/vertical_ids/active_vertical_id/permissions)",
    s == 200
    and all(k in claims for k in ("roles", "vertical_ids", "active_vertical_id", "permissions")),
    f"status={s} claims={ {k: claims.get(k) for k in ('roles','active_vertical_id','permissions')} }",
)

# UAT-4: bad OTP rejected
s2, b2 = http("POST", "/api/auth/login/", {"email": "alice@example.com", "password": "UATpass!123"})
s, b = http("POST", "/api/auth/2fa/verify/", {"temp_token": b2["temp_token"], "otp_code": "000000"})
check("UAT-4 Bad 2FA code rejected (401)", s == 401, f"status={s}")

# UAT-5: unauthenticated API access rejected
s, b = http("GET", "/api/expenses/")
check("UAT-5 Unauthenticated request rejected (401)", s == 401, f"status={s}")

# UAT-6: create expense as alice (has expense.create)
s, b = http(
    "POST",
    "/api/expenses/",
    {"title": "Client dinner", "amount": "250.00", "expense_date": "2026-07-02"},
    token=alice_access,
)
exp_id = b.get("id")
check(
    "UAT-6 Create expense (201, status=draft)",
    s == 201 and b.get("status") == "draft" and exp_id is not None,
    f"status={s} doc_status={b.get('status')}",
)

# UAT-7: submit -> pending + document number allocated
s, b = http("POST", f"/api/expenses/{exp_id}/submit/", {}, token=alice_access)
check(
    "UAT-7 Submit expense (status=pending, document_number allocated)",
    s == 200 and b.get("status") == "pending" and bool(b.get("document_number")),
    f"status={s} doc_status={b.get('status')} number={b.get('document_number')}",
)

# UAT-8: alice (no expense.approve) is forbidden from approving
s, b = http("POST", f"/api/expenses/{exp_id}/approve/", {}, token=alice_access)
check("UAT-8 Approver-permission enforced: submitter approve -> 403", s == 403, f"status={s}")

# UAT-9: bob (Approver) logs in via 2FA and approves -> approved
bob_access = login_2fa("bob@example.com")
s, b = http("POST", f"/api/expenses/{exp_id}/approve/", {"comment": "ok"}, token=bob_access)
check(
    "UAT-9 Approver approves -> status=approved",
    s == 200 and b.get("status") == "approved",
    f"status={s} doc_status={b.get('status')}",
)

# UAT-10: tenant isolation — alice's list must NOT include the RTY expense
foreign_id = Expense.global_objects.filter(vertical__code="RTY").values_list("id", flat=True).first()
s, b = http("GET", "/api/expenses/", token=alice_access)
rows = b.get("results", []) if isinstance(b, dict) else b
listed_ids = [e["id"] for e in rows if isinstance(e, dict) and "id" in e]
check(
    "UAT-10 Tenant isolation: foreign-vertical expense not visible",
    s == 200 and foreign_id not in listed_ids and exp_id in listed_ids,
    f"status={s} foreign_id={foreign_id} listed={listed_ids}",
)

# UAT-11: immutable audit trail written for the approval
from approvals.models import ApprovalWorkflowAudit  # noqa: E402

audit_actions = set(
    ApprovalWorkflowAudit.global_objects.filter(
        document_type="expense", object_id=exp_id
    ).values_list("action", flat=True)
)
check(
    "UAT-11 Audit trail written (submit + approve)",
    {"submit", "approve"}.issubset(audit_actions),
    f"actions={sorted(audit_actions)}",
)

print("=" * 70)
passed = sum(1 for _, ok, _ in results if ok)
print(f"RESULT: {passed}/{len(results)} passed")
print("=" * 70)
