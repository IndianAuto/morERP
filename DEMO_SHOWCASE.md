# MOR ERP demo and UAT showcase

The demo environment presents MOR Group as a managed business with two isolated
operating verticals: Construction (`CON`) and Realty (`RTY`). The hierarchy is
managed from the group administration, where additional businesses can own
their own verticals. It includes realistic
expenses, bills, attachments, amount-based approval chains, users with distinct
roles, and genuine immutable workflow audit entries.

## Safety

Demo commands refuse to run unless `DEMO_DATA_ENABLED=true`. Enable this only
in a local, demo, or dedicated UAT environment. Never enable demo helpers in a
production environment containing real data.

Set secrets as environment variables rather than committing them:

```powershell
$env:DEMO_DATA_ENABLED="true"
$env:DEMO_USER_PASSWORD="choose-a-temporary-demo-password"
```

Showcase accounts use password-only login so the presentation can move directly
into the ERP workflows. Django admin remains restricted to superusers.

## Prepare the showcase

Apply migrations and seed the data:

```powershell
python manage.py migrate
python manage.py seed_demo
```

The command is idempotent. Running it again repairs seed configuration and does
not duplicate the 16 showcase financial documents.

## Demo identities

| Email | Access |
|---|---|
| `admin@mor.demo` | Group-wide Django super admin |
| `requester@mor.demo` | Construction submitter |
| `pm@mor.demo` | Construction Project Manager |
| `property@mor.demo` | Realty submitter and Property Manager |
| `finance@mor.demo` | Finance Approver in both verticals |
| `cfo@mor.demo` | CFO in both verticals |

All users share `DEMO_USER_PASSWORD` in the dedicated demo environment.

## Recommended presentation flow

1. Open `/admin/` as `admin@mor.demo`.
2. Show the vertical operations overview, role assignments, approval rules, and
   the immutable approval audit.
3. Open the application as `requester@mor.demo`, create a Construction expense
   for `120000.00`, and submit it. MOR assigns a `CON-EXP-...` number.
4. Sign in as `pm@mor.demo` and complete the first approval.
5. Sign in as `finance@mor.demo` and complete the second approval.
6. Return to the admin audit list and show the submit plus two approval entries.
7. As Finance, switch from Construction to Realty and show that the Construction
   transaction is absent from the active workspace.
8. On the dashboard, open **Policy Edge Watch**. Compare Construction's
   `Eastern Structural Steel` purchase at INR 4.75 lakh against its INR 5 lakh
   escalation line, then switch to Realty to show its separate policy signal.
9. Return to group admin and show both verticals together.

The operating application always works within one active vertical. The Django
admin deliberately provides logged, group-wide visibility only to superusers.

## Automated live journey

With the backend running, execute the same core flow over HTTP:

```powershell
python manage.py runserver
python manage.py run_demo_uat
```

For another host:

```powershell
python manage.py run_demo_uat --base-url https://your-uat-host.example
```

The runner verifies login, document creation,
vertical-specific numbering, permission enforcement, two approval stages,
audit creation, vertical switching, tenant isolation, and admin registrations.
