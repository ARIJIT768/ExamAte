from django.conf import settings
from rest_framework import permissions


class IsAdminRole(permissions.BasePermission):
    """Restrict access to platform administrators."""

    def has_permission(self, request, view):
        return bool(
            request.user
            and request.user.is_authenticated
            and (request.user.role == "admin" or request.user.is_superuser)
        )


class IsEmailVerifiedForAI(permissions.BasePermission):
    """Gate AI features on verified email when REQUIRE_EMAIL_VERIFICATION_FOR_AI is enabled."""

    message = "Please verify your email address before using AI credits."

    def has_permission(self, request, view):
        if not getattr(settings, "REQUIRE_EMAIL_VERIFICATION_FOR_AI", False):
            return True
        return bool(
            request.user
            and request.user.is_authenticated
            and request.user.is_email_verified
        )
