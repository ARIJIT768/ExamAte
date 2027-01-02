from django.conf import settings
from django.db import transaction
from django.utils import timezone
from rest_framework import generics, permissions, status
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.views import TokenRefreshView

from .models import EmailVerificationToken, User
from .permissions import IsAdminRole
from .serializers import (
    AccountDeleteSerializer,
    ChangePasswordSerializer,
    LoginSerializer,
    LogoutSerializer,
    ProfileUpdateSerializer,
    RegisterSerializer,
    UserSerializer,
    VerifyEmailSerializer,
)
from .throttles import CampusSoftIPThrottle, DeviceFingerprintThrottle


def _get_client_ip(request) -> str | None:
    forwarded = request.META.get("HTTP_X_FORWARDED_FOR", "")
    if forwarded:
        ip = forwarded.split(",")[0].strip()
        if ip:
            return ip
    return request.META.get("REMOTE_ADDR") or None


class RegisterView(APIView):
    permission_classes = [permissions.AllowAny]
    throttle_classes = [DeviceFingerprintThrottle, CampusSoftIPThrottle]

    def post(self, request):
        client_ip = _get_client_ip(request)
        if client_ip and User.objects.filter(registration_ip=client_ip, is_active=True).exists():
            return Response(
                {
                    "detail": (
                        "An active account already exists from this IP address. "
                        "Delete your existing account before creating a new one."
                    )
                },
                status=status.HTTP_403_FORBIDDEN,
            )

        serializer = RegisterSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()
        if client_ip:
            user.registration_ip = client_ip
            user.save(update_fields=["registration_ip"])

        from ai_gateway.ledger import get_or_create_usage_account

        get_or_create_usage_account(user)
        refresh = RefreshToken.for_user(user)
        payload = {
            "user": UserSerializer(user).data,
            "access": str(refresh.access_token),
            "refresh": str(refresh),
        }
        if settings.DEBUG:
            latest = user.verification_tokens.first()
            if latest:
                payload["dev_verification_token"] = latest.token
        return Response(payload, status=status.HTTP_201_CREATED)


class LoginView(APIView):
    permission_classes = [permissions.AllowAny]
    throttle_classes = [DeviceFingerprintThrottle, CampusSoftIPThrottle]

    def post(self, request):
        serializer = LoginSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        user = serializer.validated_data["user"]
        return Response(
            {
                "user": UserSerializer(user).data,
                "access": serializer.validated_data["access"],
                "refresh": serializer.validated_data["refresh"],
            },
            status=status.HTTP_200_OK,
        )


class RefreshTokenView(TokenRefreshView):
    permission_classes = [permissions.AllowAny]


class LogoutView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        serializer = LogoutSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            token = RefreshToken(serializer.validated_data["refresh"])
            if str(token.payload.get("user_id", "")) != str(request.user.id):
                return Response(
                    {"detail": "You cannot revoke another user's token."},
                    status=status.HTTP_403_FORBIDDEN,
                )
            token.blacklist()
        except TokenError:
            return Response(
                {"detail": "Invalid or expired refresh token."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        return Response({"detail": "Successfully logged out."}, status=status.HTTP_200_OK)


class VerifyEmailView(APIView):
    permission_classes = [permissions.AllowAny]
    throttle_classes = [DeviceFingerprintThrottle, CampusSoftIPThrottle]

    def post(self, request):
        serializer = VerifyEmailSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        token_obj = EmailVerificationToken.objects.select_related("user").filter(
            token=serializer.validated_data["token"]
        ).first()
        if not token_obj or not token_obj.is_valid:
            return Response(
                {"detail": "Verification token is invalid or expired."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        now = timezone.now()
        with transaction.atomic():
            token_obj.used_at = now
            token_obj.save(update_fields=["used_at"])
            user = token_obj.user
            user.is_email_verified = True
            user.email_verified_at = now
            user.save(update_fields=["is_email_verified", "email_verified_at"])
        return Response({"detail": "Email verified successfully.", "is_email_verified": True})


class ResendVerificationView(APIView):
    permission_classes = [permissions.IsAuthenticated]
    throttle_classes = [DeviceFingerprintThrottle]

    def post(self, request):
        if request.user.is_email_verified:
            return Response({"detail": "Email is already verified.", "is_email_verified": True})
        token_obj = EmailVerificationToken.issue_for_user(request.user)
        response_data = {"detail": "Verification token issued."}
        if settings.DEBUG:
            response_data["dev_verification_token"] = token_obj.token
        return Response(response_data, status=status.HTTP_200_OK)


class ProfileView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        user = User.objects.select_related(
            "profile",
            "profile__university",
            "profile__regulation",
            "profile__college",
            "profile__course",
            "profile__current_semester",
        ).prefetch_related("profile__preferred_subjects").get(id=request.user.id)
        return Response(UserSerializer(user).data, status=status.HTTP_200_OK)

    def patch(self, request):
        serializer = ProfileUpdateSerializer(data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        user = serializer.update(request.user, serializer.validated_data)
        return Response(UserSerializer(user).data, status=status.HTTP_200_OK)

    def put(self, request):
        return self.patch(request)


class ChangePasswordView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        serializer = ChangePasswordSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        request.user.set_password(serializer.validated_data["new_password"])
        request.user.save(update_fields=["password"])
        return Response({"detail": "Password updated successfully."}, status=status.HTTP_200_OK)


class PrivacySummaryView(APIView):
    """Expose DPDP Act (2023) data-retention, consent, and processor transparency summary."""

    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        user = request.user
        return Response(
            {
                "privacy_notice_version": user.privacy_notice_version or getattr(settings, "DPDP_PRIVACY_NOTICE_VERSION", "2026-12-v2"),
                "dpdp_consent_accepted": user.dpdp_consent_accepted,
                "dpdp_consent_at": user.dpdp_consent_at,
                "is_adult_attested": user.is_adult_attested,
                "is_email_verified": user.is_email_verified,
                "data_footprint": {
                    "owned_documents": user.owned_documents.count(),
                    "conversations": user.conversations.count(),
                },
                "ai_processors": [
                    {
                        "name": "Cloudflare Workers AI",
                        "purpose": "Approved pilot RAG & structured academic generation",
                        "private_uploads_allowed": True,
                    },
                    {
                        "name": "OpenRouter",
                        "purpose": "Fallback structured inference (policy-filtered)",
                        "private_uploads_allowed": False,
                    },
                    {
                        "name": "Google Gemini API (Dev / Paid ZDR only)",
                        "purpose": "Local dev fixtures or approved zero-data-retention tier",
                        "private_uploads_allowed": bool(getattr(settings, "AI_ALLOW_UNPAID_GEMINI_FOR_PRIVATE_UPLOADS", False)),
                    },
                ],
            }
        )


class DeleteAccountView(APIView):
    """DPDP self-service deletion of uploaded files, chats, artifacts, and user account."""

    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        return self._delete_account(request)

    def delete(self, request):
        return self._delete_account(request)

    def _delete_account(self, request):
        serializer = AccountDeleteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        if not request.user.check_password(serializer.validated_data["password"]):
            return Response({"password": ["Incorrect password."]}, status=status.HTTP_400_BAD_REQUEST)

        # Clean up stored PDFs before deleting user cascade
        from documents.storage import delete_private_file

        for doc in request.user.owned_documents.all():
            try:
                delete_private_file(doc)
            except Exception:
                pass

        with transaction.atomic():
            request.user.delete()

        return Response({"detail": "Account and all associated study data have been deleted."}, status=status.HTTP_200_OK)


class AdminUserListView(generics.ListAPIView):
    """Controlled administrative endpoint to list users."""

    permission_classes = [IsAdminRole]
    serializer_class = UserSerializer
    queryset = User.objects.select_related("profile").all()
