from django.urls import path

from .views import (
    AdminUserListView,
    ChangePasswordView,
    DeleteAccountView,
    LoginView,
    LogoutView,
    PrivacySummaryView,
    ProfileView,
    RefreshTokenView,
    RegisterView,
    ResendVerificationView,
    VerifyEmailView,
)

urlpatterns = [
    path("register/", RegisterView.as_view(), name="auth-register"),
    path("login/", LoginView.as_view(), name="auth-login"),
    path("refresh/", RefreshTokenView.as_view(), name="auth-refresh"),
    path("logout/", LogoutView.as_view(), name="auth-logout"),
    path("verify-email/", VerifyEmailView.as_view(), name="auth-verify-email"),
    path("resend-verification/", ResendVerificationView.as_view(), name="auth-resend-verification"),
    path("profile/", ProfileView.as_view(), name="auth-profile"),
    path("change-password/", ChangePasswordView.as_view(), name="auth-change-password"),
    path("privacy-summary/", PrivacySummaryView.as_view(), name="auth-privacy-summary"),
    path("account/", DeleteAccountView.as_view(), name="auth-delete-account"),
    path("admin/users/", AdminUserListView.as_view(), name="admin-users"),
]
