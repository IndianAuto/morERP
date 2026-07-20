"""Drive the deployed HTTP API through a representative MOR demo journey."""

from __future__ import annotations

import datetime
import json
import os
import urllib.error
import urllib.request

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from approvals.models import ApprovalWorkflowAudit
from core.admin_site import mor_admin_site
from core.models import Vertical


class Command(BaseCommand):
    help = "Run the full login -> submit -> approve -> switch-vertical showcase over HTTP."

    def add_arguments(self, parser):
        parser.add_argument("--base-url", default="http://127.0.0.1:8000")

    def handle(self, *args, **options):
        if not settings.DEMO_DATA_ENABLED:
            raise CommandError("Demo UAT is disabled in this environment.")
        self.base_url = options["base_url"].rstrip("/")
        self.password = os.environ.get("DEMO_USER_PASSWORD") or (
            os.environ.get("UAT_PASSWORD") if settings.DEBUG else None
        )
        if not self.password or self.password.startswith("replace-"):
            raise CommandError("Set DEMO_USER_PASSWORD before running demo UAT.")
        try:
            construction = Vertical.objects.get(code="CON")
            realty = Vertical.objects.get(code="RTY")
        except Vertical.DoesNotExist as exc:
            raise CommandError("Run seed_demo before run_demo_uat.") from exc

        self.results = []
        requester = self._login("requester@mor.demo", construction.pk)
        self._check("Demo user signs in", bool(requester))

        unique = datetime.datetime.now(datetime.UTC).strftime("%Y%m%d%H%M%S")
        status, body = self._http(
            "POST",
            "/api/expenses/",
            {
                "title": f"Live showcase purchase {unique}",
                "vendor": "Showcase Materials Ltd",
                "category": "project",
                "amount": "120000.00",
                "expense_date": datetime.date.today().isoformat(),
                "description": "Created automatically by run_demo_uat",
            },
            requester,
        )
        document_id = body.get("id")
        self._check("Requester creates Construction draft", status == 201 and body.get("status") == "draft")

        status, body = self._http("POST", f"/api/expenses/{document_id}/submit/", {}, requester)
        number = body.get("document_number", "")
        self._check(
            "Submission allocates CON number and starts approval",
            status == 200 and body.get("status") == "pending" and number.startswith("CON-EXP-"),
        )

        status, _ = self._http("POST", f"/api/expenses/{document_id}/approve/", {}, requester)
        self._check("Requester cannot self-approve", status == 403)

        project_manager = self._login("pm@mor.demo", construction.pk)
        status, body = self._http(
            "POST", f"/api/expenses/{document_id}/approve/", {"comment": "Project scope confirmed"}, project_manager
        )
        self._check("Project Manager completes stage one", status == 200 and body.get("status") == "pending")

        finance = self._login("finance@mor.demo", construction.pk)
        status, body = self._http(
            "POST", f"/api/expenses/{document_id}/approve/", {"comment": "Budget confirmed"}, finance
        )
        self._check("Finance completes final stage", status == 200 and body.get("status") == "approved")

        actions = set(
            ApprovalWorkflowAudit.global_objects.filter(
                vertical=construction,
                document_type="expense",
                object_id=document_id,
            ).values_list("action", flat=True)
        )
        self._check("Immutable submit and approval audit exists", {"submit", "approve"}.issubset(actions))

        status, switched = self._http(
            "POST", "/api/auth/switch-vertical/", {"vertical_id": realty.pk}, finance
        )
        realty_token = switched.get("access")
        self._check("Group Finance switches to Realty", status == 200 and switched.get("active_vertical_id") == realty.pk)

        status, rows = self._http("GET", "/api/expenses/", token=realty_token)
        rows = rows.get("results", []) if isinstance(rows, dict) else rows
        listed = {row.get("id") for row in rows if isinstance(row, dict)}
        self._check("Realty workspace excludes Construction record", status == 200 and document_id not in listed)

        registered = {model._meta.label for model in mor_admin_site._registry}
        self._check(
            "MOR admin exposes verticals, documents, rules and audits",
            {"core.Business", "core.Vertical", "accounting.Expense", "accounting.Bill", "approvals.ApprovalRule", "approvals.ApprovalWorkflowAudit"}.issubset(registered),
        )

        passed = sum(ok for _, ok, _ in self.results)
        self.stdout.write("-" * 68)
        self.stdout.write(f"RESULT: {passed}/{len(self.results)} passed")
        if passed != len(self.results):
            raise CommandError("Demo UAT failed. Review the checks above.")

    def _login(self, email, vertical_id):
        status, body = self._http(
            "POST", "/api/auth/login/", {"email": email, "password": self.password, "vertical_id": vertical_id}
        )
        return body.get("access") if status == 200 else None

    def _http(self, method, path, body=None, token=None):
        data = json.dumps(body).encode() if body is not None else None
        request = urllib.request.Request(self.base_url + path, data=data, method=method)
        request.add_header("Content-Type", "application/json")
        if token:
            request.add_header("Authorization", f"Bearer {token}")
        try:
            with urllib.request.urlopen(request, timeout=10) as response:
                payload = response.read().decode()
                return response.status, json.loads(payload) if payload else {}
        except urllib.error.HTTPError as exc:
            payload = exc.read().decode()
            try:
                return exc.code, json.loads(payload) if payload else {}
            except json.JSONDecodeError:
                return exc.code, {"raw": payload}
        except urllib.error.URLError as exc:
            raise CommandError(f"Cannot reach {self.base_url}. Start the backend first. ({exc.reason})") from exc

    def _check(self, name, ok, detail=""):
        self.results.append((name, bool(ok), detail))
        style = self.style.SUCCESS if ok else self.style.ERROR
        self.stdout.write(style(f"[{'PASS' if ok else 'FAIL'}] {name}"))
