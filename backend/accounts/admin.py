from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin

from .models import EmailVerificationToken, StudentProfile, User


class StudentProfileInline(admin.StackedInline):
    model = StudentProfile
    can_delete = False
    extra = 0


@admin.register(User)
class UserAdmin(BaseUserAdmin):
    ordering = ("-date_joined",)
    list_display = (
        "email",
        "full_name",
        "role",
        "is_email_verified",
        "dpdp_consent_accepted",
        "is_active",
        "date_joined",
    )
    list_filter = ("role", "is_email_verified", "dpdp_consent_accepted", "is_active", "is_staff")
    search_fields = ("email", "full_name")
    inlines = (StudentProfileInline,)

    fieldsets = (
        (None, {"fields": ("email", "password")}),
        ("Personal info", {"fields": ("full_name", "role", "is_email_verified", "email_verified_at")}),
        (
            "DPDP & Compliance",
            {
                "fields": (
                    "dpdp_consent_accepted",
                    "dpdp_consent_at",
                    "privacy_notice_version",
                    "is_adult_attested",
                    "terms_accepted_at",
                )
            },
        ),
        ("Permissions", {"fields": ("is_active", "is_staff", "is_superuser", "groups", "user_permissions")}),
        ("Important dates", {"fields": ("last_login",)}),
    )
    add_fieldsets = (
        (
            None,
            {
                "classes": ("wide",),
                "fields": ("email", "full_name", "role", "password1", "password2"),
            },
        ),
    )


@admin.register(StudentProfile)
class StudentProfileAdmin(admin.ModelAdmin):
    list_display = ("user", "university", "regulation", "college_name", "course", "semester_number", "enrollment_id")
    search_fields = ("user__email", "user__full_name", "college_name", "enrollment_id")
    list_filter = ("university", "regulation", "course", "semester_number")


@admin.register(EmailVerificationToken)
class EmailVerificationTokenAdmin(admin.ModelAdmin):
    list_display = ("user", "expires_at", "used_at", "created_at")
    search_fields = ("user__email",)
