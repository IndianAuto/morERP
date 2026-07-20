"""
Core app models & managers — Phase 1: Tenancy & IAM.

Implements the tenant-isolation primitives and the Identity & Access
Management (IAM) domain described in ERP_venu.md:

    * Vertical            — the tenant boundary (a business vertical).
    * TenantModel         — abstract base every tenant-scoped model MUST extend.
    * VerticalManager     — default manager that auto-scopes to the active vertical.
    * User                — custom user (email login) with TOTP/2FA config fields.
    * Permission          — global catalogue of capabilities (codename-based).
    * Role                — tenant-scoped named bundle of Permissions.
    * UserVerticalRole    — assigns a User a Role within a specific Vertical.

Architecture rules honoured (see ERP_venu.md § "Non-negotiable"):
    1. Tenant isolation is enforced in the ORM via TenantModel + VerticalManager.
    3. Unscoped access is only via the explicitly-named `global_objects` manager,
       intended solely for logged Super Admin views/serializers.

NOTE: wire this up in settings with `AUTH_USER_MODEL = "core.User"`.
      This module is intentionally limited to Models & Managers (no
      Views/Serializers) per the Phase 1 scope.
"""

from __future__ import annotations

import threading

from django.contrib.auth.base_user import AbstractBaseUser, BaseUserManager
from django.contrib.auth.models import PermissionsMixin
from django.core.validators import RegexValidator
from django.db import models
from django.utils import timezone
from django.utils.translation import gettext_lazy as _


# ---------------------------------------------------------------------------
# Active-vertical context (thread-local)
# ---------------------------------------------------------------------------
# Middleware (Phase 2) is expected to call ``set_current_vertical()`` once the
# authenticated request's active vertical is resolved. VerticalManager reads it
# to transparently scope every tenant query, so application code never has to
# remember to add ``.filter(vertical=...)``.

_active = threading.local()


def set_current_vertical(vertical: "Vertical | None") -> None:
    """Bind the vertical that tenant-scoped queries should be filtered to."""
    _active.vertical = vertical


def get_current_vertical() -> "Vertical | None":
    """Return the vertical bound to the current thread, or ``None``."""
    return getattr(_active, "vertical", None)


def clear_current_vertical() -> None:
    """Unbind the active vertical (call at the end of a request/task)."""
    _active.vertical = None


# ---------------------------------------------------------------------------
# Managers
# ---------------------------------------------------------------------------
class VerticalQuerySet(models.QuerySet):
    """QuerySet exposing an explicit, self-documenting vertical filter."""

    def for_vertical(self, vertical) -> "VerticalQuerySet":
        return self.filter(vertical=vertical)


class VerticalManager(models.Manager):
    """
    Default manager for every :class:`TenantModel`.

    ``get_queryset()`` auto-filters by the thread-local active vertical. If no
    vertical is bound the queryset is returned **empty** — failing closed is the
    safe default for a multi-tenant system: it prevents a missing/forgotten
    tenant context from silently leaking another tenant's rows.

    For deliberate cross-tenant access use ``Model.global_objects`` (see
    :class:`GlobalManager`), which must only ever be reached from an explicitly
    named, audited Super Admin code path.
    """

    def get_queryset(self) -> VerticalQuerySet:
        qs = VerticalQuerySet(self.model, using=self._db)
        vertical = get_current_vertical()
        if vertical is None:
            return qs.none()
        return qs.filter(vertical=vertical)

    def for_vertical(self, vertical) -> VerticalQuerySet:
        """Bypass the thread-local and scope explicitly to ``vertical``."""
        return VerticalQuerySet(self.model, using=self._db).filter(vertical=vertical)


class GlobalManager(models.Manager):
    """
    Unscoped manager — returns rows across **all** verticals.

    Deliberately named ``global_objects`` so that every unscoped query is
    grep-able and obviously intentional. Per the architecture rules this may
    only be used inside Super Admin views/serializers, and those call sites must
    log the access.
    """

    def get_queryset(self) -> VerticalQuerySet:
        return VerticalQuerySet(self.model, using=self._db)


# ---------------------------------------------------------------------------
# Tenant abstract base
# ---------------------------------------------------------------------------
class TimeStampedModel(models.Model):
    """Reusable created/updated audit timestamps."""

    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True


class TenantModel(TimeStampedModel):
    """
    Abstract base class for every tenant-scoped model.

    Rule #1: *Every* tenant-scoped model MUST inherit from this class, which
    supplies the ``vertical`` ForeignKey and the tenant-aware default manager.

    Managers:
        * ``objects``        — :class:`VerticalManager` (auto-scoped; default).
        * ``global_objects`` — :class:`GlobalManager` (unscoped; Super Admin only).

    ``objects`` is declared first so it becomes Django's ``_default_manager``
    (used by related descriptors, ``save()`` validation, etc.).
    """

    vertical = models.ForeignKey(
        "core.Vertical",
        on_delete=models.CASCADE,
        related_name="%(class)ss",
        db_index=True,
        help_text=_("The tenant (business vertical) this row belongs to."),
    )

    objects = VerticalManager()
    global_objects = GlobalManager()

    class Meta:
        abstract = True


# ---------------------------------------------------------------------------
# Business and Vertical hierarchy
# ---------------------------------------------------------------------------
class Business(TimeStampedModel):
    """A parent operating business that owns one or more verticals."""

    name = models.CharField(max_length=150, unique=True)
    slug = models.SlugField(max_length=150, unique=True)
    code = models.CharField(
        max_length=12,
        unique=True,
        validators=[
            RegexValidator(
                regex=r"^[A-Z0-9]+$",
                message=_("Code must be uppercase letters/digits only."),
            )
        ],
        help_text=_("Short group code, e.g. 'MOR'."),
    )
    is_active = models.BooleanField(default=True, db_index=True)

    class Meta:
        ordering = ("name",)
        verbose_name = _("Business")
        verbose_name_plural = _("Businesses")

    def __str__(self) -> str:
        return self.name


class Vertical(TimeStampedModel):
    """
    A business vertical of the parent firm — the tenant boundary itself.

    Not a :class:`TenantModel`: a Vertical is the root of the tenancy tree and
    therefore is not scoped by another vertical.
    """

    business = models.ForeignKey(
        Business,
        on_delete=models.PROTECT,
        related_name="verticals",
    )
    name = models.CharField(max_length=150)
    slug = models.SlugField(
        max_length=150,
        help_text=_("URL-safe identifier, e.g. 'construction'."),
    )
    code = models.CharField(
        max_length=12,
        validators=[
            RegexValidator(
                regex=r"^[A-Z0-9]+$",
                message=_("Code must be uppercase letters/digits only."),
            )
        ],
        help_text=_("Short code used in document numbering, e.g. 'CON'."),
    )
    is_active = models.BooleanField(default=True, db_index=True)

    class Meta:
        ordering = ("business__name", "name")
        verbose_name = _("Vertical")
        verbose_name_plural = _("Verticals")
        constraints = [
            models.UniqueConstraint(fields=("business", "name"), name="uniq_vertical_name_per_business"),
            models.UniqueConstraint(fields=("business", "slug"), name="uniq_vertical_slug_per_business"),
            models.UniqueConstraint(fields=("business", "code"), name="uniq_vertical_code_per_business"),
        ]

    def __str__(self) -> str:
        return self.name


# ---------------------------------------------------------------------------
# Custom User
# ---------------------------------------------------------------------------
class UserManager(BaseUserManager):
    """Manager for the email-based custom :class:`User`."""

    use_in_migrations = True

    def _create_user(self, email: str, password: str | None, **extra_fields):
        if not email:
            raise ValueError(_("Users must have an email address."))
        email = self.normalize_email(email)
        user = self.model(email=email, **extra_fields)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_user(self, email: str, password: str | None = None, **extra_fields):
        extra_fields.setdefault("is_staff", False)
        extra_fields.setdefault("is_superuser", False)
        return self._create_user(email, password, **extra_fields)

    def create_superuser(self, email: str, password: str | None = None, **extra_fields):
        extra_fields.setdefault("is_staff", True)
        extra_fields.setdefault("is_superuser", True)
        if extra_fields.get("is_staff") is not True:
            raise ValueError(_("Superuser must have is_staff=True."))
        if extra_fields.get("is_superuser") is not True:
            raise ValueError(_("Superuser must have is_superuser=True."))
        return self._create_user(email, password, **extra_fields)


class User(AbstractBaseUser, PermissionsMixin):
    """
    Custom user with email login and TOTP/2FA configuration.

    Identity is **global** (a person may operate in several verticals); their
    tenant-scoped authorization is expressed through :class:`UserVerticalRole`,
    so User itself is intentionally not a :class:`TenantModel`.

    2FA (django-otp): the canonical TOTP secret/counters live in django-otp's
    ``TOTPDevice`` model. The fields below hold the *account-level* 2FA
    configuration the app needs at login time — whether 2FA is enabled, whether
    it has been confirmed, and (rule #2) whether it is enforced for this user.
    The two-step login flow (password -> temp token -> TOTP -> SimpleJWT) reads
    these to decide whether to demand a second factor.
    """

    email = models.EmailField(_("email address"), unique=True, db_index=True)
    first_name = models.CharField(max_length=150, blank=True)
    last_name = models.CharField(max_length=150, blank=True)

    is_active = models.BooleanField(default=True)
    is_staff = models.BooleanField(
        default=False,
        help_text=_("Designates whether the user can log into the Django admin."),
    )

    date_joined = models.DateTimeField(default=timezone.now)
    last_login_ip = models.GenericIPAddressField(null=True, blank=True)

    # --- TOTP / 2FA configuration (django-otp) --------------------------------
    is_2fa_enabled = models.BooleanField(
        default=False,
        help_text=_("Whether the user has set up a TOTP device."),
    )
    is_2fa_enforced = models.BooleanField(
        default=True,
        help_text=_(
            "Whether 2FA is mandatory for this user (rule #2). When enforced, "
            "the second factor is required even before a device is confirmed."
        ),
    )
    two_factor_confirmed_at = models.DateTimeField(
        null=True,
        blank=True,
        help_text=_("Timestamp the user first confirmed their TOTP device."),
    )

    objects = UserManager()

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS: list[str] = []  # email + password are prompted by default.

    class Meta:
        ordering = ("email",)
        verbose_name = _("User")
        verbose_name_plural = _("Users")

    def __str__(self) -> str:
        return self.email

    @property
    def full_name(self) -> str:
        return f"{self.first_name} {self.last_name}".strip()

    def get_full_name(self) -> str:
        return self.full_name or self.email

    def get_short_name(self) -> str:
        return self.first_name or self.email

    @property
    def requires_2fa(self) -> bool:
        """True when a second factor must be presented during login."""
        return self.is_2fa_enforced or self.is_2fa_enabled


# ---------------------------------------------------------------------------
# Permission (global capability catalogue)
# ---------------------------------------------------------------------------
class Permission(TimeStampedModel):
    """
    An application-level permission (capability), distinct from Django's
    ``auth.Permission``.

    Permissions are a **global** catalogue shared by all verticals; a Role
    (tenant-scoped) references the subset of permissions it grants.
    """

    codename = models.CharField(
        max_length=100,
        unique=True,
        help_text=_("Machine name, e.g. 'invoice.approve'."),
    )
    name = models.CharField(max_length=255)
    module = models.CharField(
        max_length=64,
        db_index=True,
        help_text=_("Owning module, e.g. 'accounting', 'iam'."),
    )
    description = models.TextField(blank=True)

    class Meta:
        ordering = ("module", "codename")
        verbose_name = _("Permission")
        verbose_name_plural = _("Permissions")

    def __str__(self) -> str:
        return self.codename


# ---------------------------------------------------------------------------
# Role (tenant-scoped)
# ---------------------------------------------------------------------------
class Role(TenantModel):
    """
    A named bundle of Permissions, scoped to a single Vertical.

    The same role name (e.g. "Approver") can exist independently in different
    verticals, hence uniqueness is per-(vertical, name).
    """

    name = models.CharField(max_length=100)
    description = models.CharField(max_length=255, blank=True)
    permissions = models.ManyToManyField(
        Permission,
        related_name="roles",
        blank=True,
    )
    is_system = models.BooleanField(
        default=False,
        help_text=_("System roles are seeded and cannot be deleted by tenants."),
    )

    class Meta:
        ordering = ("name",)
        verbose_name = _("Role")
        verbose_name_plural = _("Roles")
        constraints = [
            models.UniqueConstraint(
                fields=("vertical", "name"),
                name="uniq_role_name_per_vertical",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.name} ({self.vertical.code})"


# ---------------------------------------------------------------------------
# UserVerticalRole (assignment)
# ---------------------------------------------------------------------------
class UserVerticalRole(TenantModel):
    """
    Assigns a :class:`User` a :class:`Role` within a specific Vertical.

    This is the join that makes a global user actionable inside a tenant: it
    grants the user the role's permissions, but only for ``vertical``. A user
    may hold several roles across several verticals.
    """

    user = models.ForeignKey(
        "core.User",
        on_delete=models.CASCADE,
        related_name="vertical_roles",
    )
    role = models.ForeignKey(
        Role,
        on_delete=models.CASCADE,
        related_name="assignments",
    )
    is_active = models.BooleanField(default=True, db_index=True)

    class Meta:
        ordering = ("-created_at",)
        verbose_name = _("User Vertical Role")
        verbose_name_plural = _("User Vertical Roles")
        constraints = [
            models.UniqueConstraint(
                fields=("vertical", "user", "role"),
                name="uniq_user_role_per_vertical",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.user.email} → {self.role.name} @ {self.vertical.code}"
