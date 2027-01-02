import secrets
import uuid
from datetime import timedelta

from django.contrib.auth.models import AbstractBaseUser, PermissionsMixin
from django.db import models
from django.utils import timezone

from .managers import UserManager


class User(AbstractBaseUser, PermissionsMixin):
    """Custom User model using email for authentication, roles, verification, and DPDP consent."""

    class Role(models.TextChoices):
        STUDENT = "student", "Student"
        ADMIN = "admin", "Administrator"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    email = models.EmailField(unique=True, db_index=True)
    full_name = models.CharField(max_length=150)
    role = models.CharField(
        max_length=20,
        choices=Role.choices,
        default=Role.STUDENT,
        db_index=True,
    )
    is_active = models.BooleanField(default=True)
    is_staff = models.BooleanField(default=False)
    is_email_verified = models.BooleanField(default=False, db_index=True)
    email_verified_at = models.DateTimeField(null=True, blank=True)

    # DPDP Act (2023) & age-eligibility tracking
    dpdp_consent_accepted = models.BooleanField(default=False)
    dpdp_consent_at = models.DateTimeField(null=True, blank=True)
    privacy_notice_version = models.CharField(max_length=32, blank=True, default="")
    is_adult_attested = models.BooleanField(default=False)
    terms_accepted_at = models.DateTimeField(null=True, blank=True)
    registration_ip = models.GenericIPAddressField(null=True, blank=True, db_index=True)

    date_joined = models.DateTimeField(auto_now_add=True)

    objects = UserManager()

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = ["full_name"]

    class Meta:
        ordering = ["-date_joined"]

    def __str__(self) -> str:
        return f"{self.full_name} <{self.email}>"


class IPUsagePool(models.Model):
    """Synchronized monthly usage pool per IP so deleting & recreating accounts preserves used credits."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    ip_address = models.GenericIPAddressField(unique=True, db_index=True)
    credits_used = models.PositiveIntegerField(default=0)
    ocr_pages_used = models.PositiveIntegerField(default=0)
    exports_used = models.PositiveIntegerField(default=0)
    period_start = models.DateField(default=timezone.localdate)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-updated_at"]

    def __str__(self) -> str:
        return f"IPUsagePool({self.ip_address}: {self.credits_used} cr)"


class EmailVerificationToken(models.Model):
    """Single-use verification token to gate AI credits on verified student emails."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name="verification_tokens",
    )
    token = models.CharField(max_length=96, unique=True, db_index=True)
    expires_at = models.DateTimeField()
    used_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    @classmethod
    def issue_for_user(cls, user: User, hours: int = 24) -> "EmailVerificationToken":
        return cls.objects.create(
            user=user,
            token=secrets.token_urlsafe(32),
            expires_at=timezone.now() + timedelta(hours=hours),
        )

    @property
    def is_valid(self) -> bool:
        return self.used_at is None and timezone.now() < self.expires_at


class StudentProfile(models.Model):
    """Academic profile associated with a User."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.OneToOneField(
        User,
        on_delete=models.CASCADE,
        related_name="profile",
    )
    university = models.ForeignKey(
        "academics.University",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="students",
    )
    regulation = models.ForeignKey(
        "academics.Regulation",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="students",
    )
    college = models.ForeignKey(
        "academics.College",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="students",
    )
    college_name = models.CharField(max_length=255, blank=True)
    course = models.ForeignKey(
        "academics.Course",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="students",
    )
    current_semester = models.ForeignKey(
        "academics.Semester",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="students",
    )
    semester_number = models.PositiveSmallIntegerField(default=1)
    enrollment_id = models.CharField(max_length=64, blank=True)
    preferred_subjects = models.ManyToManyField(
        "academics.Subject",
        blank=True,
        related_name="interested_students",
    )
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self) -> str:
        return f"Profile({self.user.email})"
