# **MoR ERP**

## **What this is**

Multi-tenant ("Vertical") ERP for a parent firm with several business verticals.  
Financial documents (bills/invoices/expenses/POs) go through a configurable  
multi-level approval matrix. Hosted on DigitalOcean.

## **Stack (do not deviate without asking)**

* Backend: Python 3.12+, Django, Django REST Framework (DRF), django-otp (for 2FA)  
* DB: PostgreSQL (DigitalOcean Managed DB)  
* Background jobs: Celery \+ Redis broker  
* Frontend: React \+ TypeScript, Tailwind, Shadcn UI, Vite, PWA (vite-plugin-pwa)  
* UX Libraries: cmdk (for Command Palette), sonner (Toast notifications), react-dropzone  
* Object storage: DigitalOcean Spaces (S3-compatible) via django-storages, signed URLs only  
* Deployment: Docker → DigitalOcean App Platform

## **UX & Ease of Use Standards (Strict)**

1. **Frictionless Navigation:** Implement a Command Palette (Cmd+K / Ctrl+K) for global search (e.g., jump directly to "Invoice \#1024" or "Create Expense").  
2. **Responsive Feedback:** Every action must have a toast notification (Success/Error). Use optimistic UI updates for approvals (update UI instantly, sync in background).  
3. **Graceful Loading:** Use skeleton loaders instead of spinning wheels for data fetching to prevent layout shift.  
4. **Data Entry:** Forms must support drag-and-drop for file uploads (receipts/documents).  
5. **Mobile-First Approvals:** The approval dashboard must feature large, thumb-friendly tap targets and swipeable cards on mobile devices.

## **Non-negotiable architecture rules**

1. **Tenant isolation is enforced in the Django ORM.** Every tenant-scoped model MUST inherit from a custom TenantModel abstract base class with a vertical ForeignKey. Use a custom default Manager (VerticalManager).  
2. **Security:** TOTP-based 2FA is mandatory. The login flow must issue a temporary token upon password validation, which is then exchanged for the final SimpleJWT tokens upon 2FA verification.  
3. Unscoped queries are only allowed in explicitly-named Super Admin views/serializers, logged meticulously.  
4. All monetary columns are DecimalField, never FloatField.  
5. Document numbers come from a custom DB-level sequence using select\_for\_update() (scoped by VerticalId \+ doc type \+ fiscal year).  
6. State changes touching \>1 table happen inside with transaction.atomic():.  
7. Approval logic lives in an ApprovalRule data model, evaluated by a dedicated Python service class.  
8. Every approve/reject action writes an immutable row to ApprovalWorkflowAudit.

## **Core modules (build order)**

1. Tenancy & IAM — Vertical, Custom User Model, Role, Permission, UserVerticalRole, 2FA Setup.  
2. Authentication Layer — 2-Step Login (Password \-\> 2FA \-\> JWT).  
3. Approval Engine — ApprovalRule, ApprovalWorkflowAudit.  
4. Accounting — Expense, Bill, DocumentSequence.  
5. CRM/Sales — Customer, Invoice.  
6. Frontend App Shell & UX — Command Palette, Sidebar, PWA setup.

## **Workflow expectations for AI/Claude**

* **Work in phases, wait for my go-ahead between them.**  
* Before writing code for a new app, show me the models.py and a one-paragraph plan; wait for confirmation.  
* Write Pytest tests for the ApprovalEngine, tenant manager, and 2FA login flow.  
* Make minimal, scoped changes. Don't refactor unrelated files.