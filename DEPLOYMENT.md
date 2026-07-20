# Showcase deployment: DigitalOcean App Platform + Neon

The repository includes `.do/app.yaml` for one public application URL:

- `/` is the React static site (free App Platform component).
- `/api`, `/admin`, `/static`, and `/healthz` route to the Django service.
- PostgreSQL is provided by Neon; SQLite must not be used in production.
- Private receipt and bill files are stored in DigitalOcean Spaces. App
  Platform's local filesystem is intentionally never used for persistent data.
- A pre-deploy job applies migrations before new application code goes live.

## 1. Create the Neon database

Create a Neon project in the same general region as DigitalOcean NYC, then copy
the **pooled** connection string. Ensure it includes `sslmode=require`.

## 2. Create private document storage

Create a **Standard Storage** Space in the same region as the API service. For
the included `nyc` App Platform region, the example configuration uses `nyc3`.

- Keep file listing restricted/private.
- Keep every object private; do not enable public-read ACLs.
- Leave the CDN disabled because these are private financial documents.
- Do not put a customer, company, email address, or other private identifier in
  the globally visible bucket name.
- Create a dedicated limited-access key for this application with
  Read/Write/Delete permission on this Space only.
- Save the secret when it is displayed; DigitalOcean shows it only once.

Production refuses to start without these values, preventing an accidental
fallback to ephemeral local storage:

```text
SPACES_BUCKET_NAME=<private-space-name>
SPACES_REGION=nyc3
SPACES_ENDPOINT_URL=https://nyc3.digitaloceanspaces.com
SPACES_ACCESS_KEY_ID=<limited-access-key>
SPACES_SECRET_ACCESS_KEY=<secret-shown-once>
```

Objects are uploaded with no public ACL and `private, no-store` cache headers.
The UI never receives a public object URL; Django opens the object only after
the normal tenant and document-view permission checks succeed.

## 3. Configure secrets

Do **not** place real values in `.do/app.yaml`, `.env`, GitHub, screenshots, or
this chat. During App Platform creation, open each `api` and `migrate` component
and enter the following environment variables in the DigitalOcean control
panel. Select **Encrypt** for every value marked secret:

- `DATABASE_URL` — Neon pooled connection string — secret
- `SECRET_KEY` — long random value — secret
- `JWT_SIGNING_KEY` — different long random value — secret
- `SPACES_ACCESS_KEY_ID` — dedicated limited-access key — secret
- `SPACES_SECRET_ACCESS_KEY` — corresponding key secret — secret
- `SPACES_BUCKET_NAME`, `SPACES_REGION`, `SPACES_ENDPOINT_URL` — general

App Platform encrypts secret values and keeps them out of build, deployment,
and application logs. Limit Owner/Member and console access to trusted people;
anyone who can change production code or open its console can potentially read
runtime secrets.

Generate secrets locally with:

```powershell
.\.venv\Scripts\python.exe -c "import secrets; print(secrets.token_urlsafe(64))"
```

## 4. Create the App Platform app

Connect the `IndianAuto/morERP` GitHub repository in DigitalOcean App Platform.
DigitalOcean detects `.do/app.yaml`; review the components and deploy.

Expected recurring platform cost is the single 512 MiB API service. The static
site is free. Pre-deploy jobs are billed only while they run.

## 5. Create the showcase users and data

After the first successful deployment, use the App Platform console for the API
component:

Configure `DEMO_DATA_ENABLED=true` and a secret `DEMO_USER_PASSWORD` only on a
dedicated showcase/UAT deployment, then run:

```bash
python manage.py seed_demo
```

Use the group administration at `/admin/`. Do not publish the shared demo
password. Leave `DEMO_DATA_ENABLED` unset on
every production environment containing real data. See `DEMO_SHOWCASE.md` for
the identities, walkthrough, and automated live UAT command.

## Custom domain

When adding a custom domain, extend both variables on the API component:

```text
DJANGO_ALLOWED_HOSTS=.ondigitalocean.app,app.example.com
CSRF_TRUSTED_ORIGINS=https://*.ondigitalocean.app,https://app.example.com
```

## Optional services

Redis, Celery workers, and scheduled approval reminders are not required for
the first showcase. Spaces is required because receipt uploads are persistent
application data.
