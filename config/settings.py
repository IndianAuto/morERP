"""
Django settings for the MoR ERP project (config).

Minimal, environment-driven settings sufficient to run Phase 1 (Tenancy & IAM)
and Phase 2 (Authentication Layer). Production hardening (Spaces, Celery, etc.)
is deferred to later phases per ERP_venu.md.
"""

from datetime import timedelta
from pathlib import Path

import environ
from django.core.exceptions import ImproperlyConfigured

BASE_DIR = Path(__file__).resolve().parent.parent

# Load environment from the project-root .env (if present). Real env vars
# always take precedence over .env values.
env = environ.Env(
    DEBUG=(bool, False),
    DEMO_DATA_ENABLED=(bool, False),
)
environ.Env.read_env(BASE_DIR / ".env")

DEBUG = env.bool("DEBUG", default=True)
DEMO_DATA_ENABLED = env.bool("DEMO_DATA_ENABLED", default=DEBUG)
SECRET_KEY = env(
    "SECRET_KEY",
    default="dev-insecure-change-me-in-production" if DEBUG else environ.Env.NOTSET,
)
ALLOWED_HOSTS = env.list(
    "DJANGO_ALLOWED_HOSTS",
    default=["localhost", "127.0.0.1", ".ondigitalocean.app"],
)
CSRF_TRUSTED_ORIGINS = env.list(
    "CSRF_TRUSTED_ORIGINS",
    default=["https://*.ondigitalocean.app"] if not DEBUG else [],
)

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    # Third-party
    "rest_framework",
    "rest_framework_simplejwt",
    "rest_framework_simplejwt.token_blacklist",
    "django_otp",
    "django_otp.plugins.otp_totp",
    # Local
    "core",
    "authentication",
    "approvals",
    "accounting",
]

MIDDLEWARE = [
    # DigitalOcean probes the container by private IP, before public ingress.
    "config.middleware.PlatformHealthCheckMiddleware",
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    # Binds/unbinds the active vertical for VerticalManager scoping.
    "core.middleware.CurrentVerticalMiddleware",
]

ROOT_URLCONF = "config.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.debug",
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

WSGI_APPLICATION = "config.wsgi.application"

# PostgreSQL in every real environment (ERP_venu.md), configured via a single
# DATABASE_URL. SQLite is deliberately limited to local development and tests.
database_url = env("DATABASE_URL", default="")
if not DEBUG and not database_url.startswith(("postgres://", "postgresql://")):
    raise ImproperlyConfigured(
        "A PostgreSQL DATABASE_URL is required when DEBUG=false."
    )
DATABASES = {
    "default": env.db(
        default=database_url or f"sqlite:///{BASE_DIR / 'db.sqlite3'}",
    )
}
DATABASES["default"]["CONN_MAX_AGE"] = env.int("DB_CONN_MAX_AGE", default=60)
DATABASES["default"]["CONN_HEALTH_CHECKS"] = True

AUTH_USER_MODEL = "core.User"

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

LANGUAGE_CODE = "en-us"
TIME_ZONE = "UTC"
USE_I18N = True
USE_TZ = True

STATIC_URL = "/static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
MEDIA_ROOT = BASE_DIR / "media"
STORAGES = {
    "default": {
        "BACKEND": "django.core.files.storage.FileSystemStorage",
    },
    "staticfiles": {
        "BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage",
    },
}

# App Platform containers have ephemeral filesystems. Production therefore
# fails closed unless private, S3-compatible object storage is configured.
# Development deliberately keeps using MEDIA_ROOT for a fast local workflow.
if not DEBUG:
    spaces_config = {
        "bucket_name": env("SPACES_BUCKET_NAME", default=""),
        "access_key": env("SPACES_ACCESS_KEY_ID", default=""),
        "secret_key": env("SPACES_SECRET_ACCESS_KEY", default=""),
        "region_name": env("SPACES_REGION", default="nyc3"),
        "endpoint_url": env("SPACES_ENDPOINT_URL", default=""),
    }
    missing_spaces = [key for key, value in spaces_config.items() if not value]
    if missing_spaces:
        raise ImproperlyConfigured(
            "Private document storage is required in production. Missing Spaces settings: "
            + ", ".join(missing_spaces)
        )
    STORAGES["default"] = {
        "BACKEND": "storages.backends.s3.S3Storage",
        "OPTIONS": {
            **spaces_config,
            "default_acl": None,
            "querystring_auth": True,
            "querystring_expire": 300,
            "file_overwrite": False,
            "addressing_style": "virtual",
            "object_parameters": {
                "CacheControl": "private, no-store",
            },
        },
    }
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# App Platform terminates TLS at its load balancer and forwards the original
# scheme/host. These settings make Django generate and validate HTTPS URLs
# correctly without weakening local development.
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
USE_X_FORWARDED_HOST = True

if not DEBUG:
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True
    SECURE_SSL_REDIRECT = True
    # Platform liveness probes reach the container over the internal network.
    SECURE_REDIRECT_EXEMPT = [r"^healthz$"]
    SECURE_HSTS_SECONDS = env.int("SECURE_HSTS_SECONDS", default=3600)
    SECURE_HSTS_INCLUDE_SUBDOMAINS = True
    SECURE_HSTS_PRELOAD = False
    SECURE_CONTENT_TYPE_NOSNIFF = True
    X_FRAME_OPTIONS = "DENY"

# --- DRF -------------------------------------------------------------------
REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": (
        "authentication.authentication.VerticalJWTAuthentication",
    ),
    "DEFAULT_PERMISSION_CLASSES": (
        "rest_framework.permissions.IsAuthenticated",
    ),
}

# --- SimpleJWT -------------------------------------------------------------
SIMPLE_JWT = {
    "ACCESS_TOKEN_LIFETIME": timedelta(minutes=30),
    "REFRESH_TOKEN_LIFETIME": timedelta(days=1),
    "ROTATE_REFRESH_TOKENS": True,
    "BLACKLIST_AFTER_ROTATION": True,
    "AUTH_HEADER_TYPES": ("Bearer",),
    "SIGNING_KEY": env("JWT_SIGNING_KEY", default=SECRET_KEY),
    "USER_ID_FIELD": "id",
    "USER_ID_CLAIM": "user_id",
}

# Lifetime of the short-lived pre-auth (2FA-pending) token.
PRE_AUTH_TOKEN_LIFETIME = timedelta(minutes=5)

# Issuer name shown in authenticator apps when provisioning TOTP.
OTP_TOTP_ISSUER = env("OTP_TOTP_ISSUER", default="MoR ERP")

# --- Celery ----------------------------------------------------------------
CELERY_BROKER_URL = env("CELERY_BROKER_URL", default="redis://localhost:6379/0")
CELERY_RESULT_BACKEND = env("CELERY_RESULT_BACKEND", default="redis://localhost:6379/0")
CELERY_TASK_ALWAYS_EAGER = env.bool("CELERY_TASK_ALWAYS_EAGER", default=False)
CELERY_BEAT_SCHEDULE = {
    "check-overdue-approvals-hourly": {
        "task": "approvals.check_overdue_approvals",
        "schedule": 60 * 60,  # every hour
    },
}

# A document pending approval longer than this (hours) is considered overdue.
OVERDUE_APPROVAL_HOURS = env.int("OVERDUE_APPROVAL_HOURS", default=48)
