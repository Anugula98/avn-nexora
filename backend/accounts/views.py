from __future__ import annotations

from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import transaction
from django.middleware.csrf import get_token
from django.shortcuts import get_object_or_404
from django.utils.decorators import method_decorator
from django.views.decorators.csrf import ensure_csrf_cookie
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.authentication import SessionAuthentication
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts import services
from accounts.models import Address, User
from accounts.rbac import RBACPermission
from accounts.serializers import (
    AddressSerializer,
    AdminUserCreateSerializer,
    AdminUserUpdateSerializer,
    LoginSerializer,
    MFACodeSerializer,
    PasswordResetConfirmSerializer,
    PasswordResetRequestSerializer,
    ProfileUpdateSerializer,
    RegisterSerializer,
    ResendVerificationSerializer,
    UserSerializer,
    VerifyEmailSerializer,
)
from audit.services import list_audit_logs, record_audit_event
from common.ratelimit import get_client_ip, is_rate_limited
from common.services import is_enabled as is_flag_enabled
from common.services import list_flags, set_flag


def _rate_limit_response() -> Response:
    return Response(
        {"detail": "Too many requests. Please try again later."},
        status=status.HTTP_429_TOO_MANY_REQUESTS,
    )


class CsrfCookieView(APIView):
    permission_classes = [AllowAny]

    @extend_schema(responses=OpenApiTypes.OBJECT)
    @method_decorator(ensure_csrf_cookie)
    def get(self, request: Request) -> Response:
        return Response(
            {"detail": "CSRF cookie set.", "csrfToken": get_token(request)},
            status=status.HTTP_200_OK,
        )


class RegisterView(APIView):
    permission_classes = [AllowAny]

    @extend_schema(
        request=RegisterSerializer, responses={200: OpenApiTypes.OBJECT, 201: OpenApiTypes.OBJECT}
    )
    def post(self, request: Request) -> Response:
        ip = get_client_ip(request)
        if is_rate_limited("register", ip, limit=5, window_seconds=60):
            return _rate_limit_response()

        serializer = RegisterSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user, _ = services.register_user(
            email=serializer.validated_data["email"],
            password=serializer.validated_data["password"],
            full_name=serializer.validated_data.get("full_name", ""),
            phone=serializer.validated_data.get("phone", ""),
            ip_address=ip,
            user_agent=request.META.get("HTTP_USER_AGENT", ""),
        )
        return Response(
            {
                "detail": (
                    "Registration successful. Please check your email to verify your account."
                ),
                "user": UserSerializer(user).data,
            },
            status=status.HTTP_201_CREATED,
        )


class VerifyEmailView(APIView):
    permission_classes = [AllowAny]

    @extend_schema(request=VerifyEmailSerializer, responses=OpenApiTypes.OBJECT)
    def post(self, request: Request) -> Response:
        serializer = VerifyEmailSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            user = services.verify_email_token(
                token=serializer.validated_data["token"],
                ip_address=get_client_ip(request),
                user_agent=request.META.get("HTTP_USER_AGENT", ""),
            )
        except DjangoValidationError as exc:
            return Response({"detail": exc.message}, status=status.HTTP_400_BAD_REQUEST)
        return Response(
            {"detail": "Email verified successfully.", "user": UserSerializer(user).data},
            status=status.HTTP_200_OK,
        )


class ResendVerificationView(APIView):
    permission_classes = [AllowAny]

    @extend_schema(request=ResendVerificationSerializer, responses=OpenApiTypes.OBJECT)
    def post(self, request: Request) -> Response:
        ip = get_client_ip(request)
        if is_rate_limited("resend_verification", ip, limit=5, window_seconds=60):
            return _rate_limit_response()
        serializer = ResendVerificationSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        email = serializer.validated_data["email"].strip().lower()
        # Counted for every address, known or not: the limit must not tell them apart.
        if is_rate_limited("resend_verification_to", email, limit=3, window_seconds=3600):
            return _rate_limit_response()
        services.resend_verification_email(email=email)
        return Response(
            {
                "detail": (
                    "If this address has an account that is not confirmed yet, "
                    "we have sent a new link. It works for 24 hours."
                )
            },
            status=status.HTTP_200_OK,
        )


class LoginView(APIView):
    permission_classes = [AllowAny]

    @extend_schema(request=LoginSerializer, responses=OpenApiTypes.OBJECT)
    def post(self, request: Request) -> Response:
        # SessionAuthentication checks CSRF only for signed-in requests; login is anonymous, so
        # check it here (login CSRF). Raises PermissionDenied -> 403 with a JSON "detail".
        SessionAuthentication().enforce_csrf(request)
        ip = get_client_ip(request)
        email_key = str(request.data.get("email", "")).strip().lower()
        if is_rate_limited("login", f"{ip}:{email_key}", limit=5, window_seconds=60):
            return _rate_limit_response()

        serializer = LoginSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            user = services.authenticate_and_login(
                request=request._request,
                email=serializer.validated_data["email"],
                password=serializer.validated_data["password"],
                totp_code=serializer.validated_data.get("totp_code", ""),
                ip_address=ip,
                user_agent=request.META.get("HTTP_USER_AGENT", ""),
            )
        except DjangoValidationError as exc:
            body = {"detail": exc.message}
            if exc.code == "email_not_verified":
                body["code"] = exc.code  # the shop then offers to send the email again
            return Response(body, status=status.HTTP_400_BAD_REQUEST)
        return Response({"user": UserSerializer(user).data}, status=status.HTTP_200_OK)


class MyDataExportView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(responses=OpenApiTypes.OBJECT)
    def get(self, request: Request) -> Response:
        payload = services.export_user_data(
            user=request.user,  # type: ignore[arg-type]
            ip_address=get_client_ip(request),
            user_agent=request.META.get("HTTP_USER_AGENT", ""),
        )
        return Response(payload, status=status.HTTP_200_OK)


class MyAccountDeleteView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(request=OpenApiTypes.OBJECT, responses=OpenApiTypes.OBJECT)
    def post(self, request: Request) -> Response:
        password = str(request.data.get("password") or "")
        reason = str(request.data.get("reason") or "")
        try:
            result = services.request_account_deletion(
                user=request.user,  # type: ignore[arg-type]
                password=password,
                reason=reason,
                ip_address=get_client_ip(request),
                user_agent=request.META.get("HTTP_USER_AGENT", ""),
            )
        except DjangoValidationError as exc:
            return Response({"detail": exc.message}, status=status.HTTP_400_BAD_REQUEST)
        logout(request)
        return Response(result, status=status.HTTP_200_OK)


class LogoutView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(request=OpenApiTypes.OBJECT, responses=OpenApiTypes.OBJECT)
    def post(self, request: Request) -> Response:
        services.logout_user(
            request=request._request,
            ip_address=get_client_ip(request),
            user_agent=request.META.get("HTTP_USER_AGENT", ""),
        )
        return Response({"detail": "Logged out."}, status=status.HTTP_200_OK)


class PasswordResetRequestView(APIView):
    permission_classes = [AllowAny]

    @extend_schema(request=PasswordResetRequestSerializer, responses=OpenApiTypes.OBJECT)
    def post(self, request: Request) -> Response:
        ip = get_client_ip(request)
        if is_rate_limited("password_reset", ip, limit=5, window_seconds=60):
            return _rate_limit_response()

        serializer = PasswordResetRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        services.request_password_reset(email=serializer.validated_data["email"])
        return Response(
            {"detail": "If an account exists for that email, a reset link has been sent."},
            status=status.HTTP_200_OK,
        )


class PasswordResetConfirmView(APIView):
    permission_classes = [AllowAny]

    @extend_schema(request=PasswordResetConfirmSerializer, responses=OpenApiTypes.OBJECT)
    def post(self, request: Request) -> Response:
        serializer = PasswordResetConfirmSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            services.confirm_password_reset(
                uid=serializer.validated_data["uid"],
                token=serializer.validated_data["token"],
                new_password=serializer.validated_data["new_password"],
                ip_address=get_client_ip(request),
                user_agent=request.META.get("HTTP_USER_AGENT", ""),
            )
        except DjangoValidationError as exc:
            return Response({"detail": exc.message}, status=status.HTTP_400_BAD_REQUEST)
        return Response({"detail": "Password has been reset."}, status=status.HTTP_200_OK)


class MeView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(responses=OpenApiTypes.OBJECT)
    def get(self, request: Request) -> Response:
        return Response(
            {
                "user": UserSerializer(request.user).data,
                "mfa_required_flag": is_flag_enabled("mfa_required"),
            },
            status=status.HTTP_200_OK,
        )

    @extend_schema(request=ProfileUpdateSerializer, responses=OpenApiTypes.OBJECT)
    def patch(self, request: Request) -> Response:
        serializer = ProfileUpdateSerializer(data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        user = services.update_profile(
            user=request.user,  # type: ignore[arg-type]
            data=serializer.validated_data,
            actor=request.user,  # type: ignore[arg-type]
            ip_address=get_client_ip(request),
            user_agent=request.META.get("HTTP_USER_AGENT", ""),
        )
        return Response({"user": UserSerializer(user).data}, status=status.HTTP_200_OK)


class MyDataExportView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(responses=OpenApiTypes.OBJECT)
    def get(self, request: Request) -> Response:
        payload = services.export_user_data(
            user=request.user,  # type: ignore[arg-type]
            ip_address=get_client_ip(request),
            user_agent=request.META.get("HTTP_USER_AGENT", ""),
        )
        return Response(payload, status=status.HTTP_200_OK)


class MyAccountDeleteView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(request=OpenApiTypes.OBJECT, responses=OpenApiTypes.OBJECT)
    def post(self, request: Request) -> Response:
        password = str(request.data.get("password") or "")
        reason = str(request.data.get("reason") or "")
        try:
            result = services.request_account_deletion(
                user=request.user,  # type: ignore[arg-type]
                password=password,
                reason=reason,
                ip_address=get_client_ip(request),
                user_agent=request.META.get("HTTP_USER_AGENT", ""),
            )
        except DjangoValidationError as exc:
            return Response({"detail": exc.message}, status=status.HTTP_400_BAD_REQUEST)
        logout(request)
        return Response(result, status=status.HTTP_200_OK)


class AddressListCreateView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(responses=AddressSerializer(many=True))
    def get(self, request: Request) -> Response:
        addresses = Address.objects.filter(user_id=request.user.pk)
        return Response(AddressSerializer(addresses, many=True).data, status=status.HTTP_200_OK)

    @extend_schema(
        request=AddressSerializer, responses={200: AddressSerializer, 201: AddressSerializer}
    )
    def post(self, request: Request) -> Response:
        serializer = AddressSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        address, created = services.save_address(
            user=request.user,  # type: ignore[arg-type]
            validated_data=serializer.validated_data,
            ip_address=get_client_ip(request),
            user_agent=request.META.get("HTTP_USER_AGENT", ""),
        )
        return Response(
            AddressSerializer(address).data,
            status=status.HTTP_201_CREATED if created else status.HTTP_200_OK,
        )


class AddressDetailView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(request=AddressSerializer, responses=AddressSerializer)
    def patch(self, request: Request, address_id: int) -> Response:
        address = get_object_or_404(Address, pk=address_id, user=request.user)
        serializer = AddressSerializer(address, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        address = services.update_address(
            user=request.user,  # type: ignore[arg-type]
            address=address,
            validated_data=serializer.validated_data,
            ip_address=get_client_ip(request),
            user_agent=request.META.get("HTTP_USER_AGENT", ""),
        )
        return Response(AddressSerializer(address).data, status=status.HTTP_200_OK)

    @extend_schema(responses={204: None})
    def delete(self, request: Request, address_id: int) -> Response:
        address = get_object_or_404(Address, pk=address_id, user=request.user)
        services.delete_address(
            user=request.user,  # type: ignore[arg-type]
            address=address,
            ip_address=get_client_ip(request),
            user_agent=request.META.get("HTTP_USER_AGENT", ""),
        )
        return Response(status=status.HTTP_204_NO_CONTENT)


class MFASetupView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(request=OpenApiTypes.OBJECT, responses=OpenApiTypes.OBJECT)
    def post(self, request: Request) -> Response:
        try:
            data = services.setup_mfa(request.user)  # type: ignore[arg-type]
        except DjangoValidationError as exc:
            return Response({"detail": exc.message}, status=status.HTTP_400_BAD_REQUEST)
        return Response(data, status=status.HTTP_200_OK)


class MFAEnableView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(request=MFACodeSerializer, responses=OpenApiTypes.OBJECT)
    def post(self, request: Request) -> Response:
        serializer = MFACodeSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            user = services.enable_mfa(
                user=request.user,  # type: ignore[arg-type]
                code=serializer.validated_data["code"],
                ip_address=get_client_ip(request),
                user_agent=request.META.get("HTTP_USER_AGENT", ""),
            )
        except DjangoValidationError as exc:
            return Response({"detail": exc.message}, status=status.HTTP_400_BAD_REQUEST)
        return Response({"user": UserSerializer(user).data}, status=status.HTTP_200_OK)


class MyDataExportView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(responses=OpenApiTypes.OBJECT)
    def get(self, request: Request) -> Response:
        payload = services.export_user_data(
            user=request.user,  # type: ignore[arg-type]
            ip_address=get_client_ip(request),
            user_agent=request.META.get("HTTP_USER_AGENT", ""),
        )
        return Response(payload, status=status.HTTP_200_OK)


class MyAccountDeleteView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(request=OpenApiTypes.OBJECT, responses=OpenApiTypes.OBJECT)
    def post(self, request: Request) -> Response:
        password = str(request.data.get("password") or "")
        reason = str(request.data.get("reason") or "")
        try:
            result = services.request_account_deletion(
                user=request.user,  # type: ignore[arg-type]
                password=password,
                reason=reason,
                ip_address=get_client_ip(request),
                user_agent=request.META.get("HTTP_USER_AGENT", ""),
            )
        except DjangoValidationError as exc:
            return Response({"detail": exc.message}, status=status.HTTP_400_BAD_REQUEST)
        logout(request)
        return Response(result, status=status.HTTP_200_OK)


class MFADisableView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(request=MFACodeSerializer, responses=OpenApiTypes.OBJECT)
    def post(self, request: Request) -> Response:
        serializer = MFACodeSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            user = services.disable_mfa(
                user=request.user,  # type: ignore[arg-type]
                code=serializer.validated_data["code"],
                ip_address=get_client_ip(request),
                user_agent=request.META.get("HTTP_USER_AGENT", ""),
            )
        except DjangoValidationError as exc:
            return Response({"detail": exc.message}, status=status.HTTP_400_BAD_REQUEST)
        return Response({"user": UserSerializer(user).data}, status=status.HTTP_200_OK)


class MyDataExportView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(responses=OpenApiTypes.OBJECT)
    def get(self, request: Request) -> Response:
        payload = services.export_user_data(
            user=request.user,  # type: ignore[arg-type]
            ip_address=get_client_ip(request),
            user_agent=request.META.get("HTTP_USER_AGENT", ""),
        )
        return Response(payload, status=status.HTTP_200_OK)


class MyAccountDeleteView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(request=OpenApiTypes.OBJECT, responses=OpenApiTypes.OBJECT)
    def post(self, request: Request) -> Response:
        password = str(request.data.get("password") or "")
        reason = str(request.data.get("reason") or "")
        try:
            result = services.request_account_deletion(
                user=request.user,  # type: ignore[arg-type]
                password=password,
                reason=reason,
                ip_address=get_client_ip(request),
                user_agent=request.META.get("HTTP_USER_AGENT", ""),
            )
        except DjangoValidationError as exc:
            return Response({"detail": exc.message}, status=status.HTTP_400_BAD_REQUEST)
        logout(request)
        return Response(result, status=status.HTTP_200_OK)


class AdminUserListCreateView(APIView):
    permission_classes = [RBACPermission]
    required_permission = "accounts.manage_user"

    @extend_schema(responses=UserSerializer(many=True))
    def get(self, request: Request) -> Response:
        users = User.objects.prefetch_related("groups").all()
        return Response(UserSerializer(users, many=True).data, status=status.HTTP_200_OK)

    @extend_schema(request=AdminUserCreateSerializer, responses={201: UserSerializer})
    def post(self, request: Request) -> Response:
        serializer = AdminUserCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            user = services.admin_create_user(
                actor=request.user,  # type: ignore[arg-type]
                email=serializer.validated_data["email"],
                password=serializer.validated_data["password"],
                full_name=serializer.validated_data.get("full_name", ""),
                phone=serializer.validated_data.get("phone", ""),
                role=serializer.validated_data.get("role", "Customer"),
                is_email_verified=serializer.validated_data.get("is_email_verified", True),
                ip_address=get_client_ip(request),
                user_agent=request.META.get("HTTP_USER_AGENT", ""),
            )
        except DjangoValidationError as exc:
            return Response({"detail": exc.message}, status=status.HTTP_400_BAD_REQUEST)
        return Response(UserSerializer(user).data, status=status.HTTP_201_CREATED)


class AdminUserDetailView(APIView):
    permission_classes = [RBACPermission]
    required_permission = "accounts.manage_user"

    @extend_schema(responses=UserSerializer)
    def get(self, request: Request, user_id: int) -> Response:
        target = get_object_or_404(User, pk=user_id)
        return Response(UserSerializer(target).data, status=status.HTTP_200_OK)

    @extend_schema(request=AdminUserUpdateSerializer, responses=UserSerializer)
    def patch(self, request: Request, user_id: int) -> Response:
        target = get_object_or_404(User, pk=user_id)
        serializer = AdminUserUpdateSerializer(data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        try:
            updated = services.admin_update_user(
                actor=request.user,  # type: ignore[arg-type]
                target=target,
                data=serializer.validated_data,
                ip_address=get_client_ip(request),
                user_agent=request.META.get("HTTP_USER_AGENT", ""),
            )
        except DjangoValidationError as exc:
            return Response({"detail": exc.message}, status=status.HTTP_400_BAD_REQUEST)
        return Response(UserSerializer(updated).data, status=status.HTTP_200_OK)


class AdminAuditLogListView(APIView):
    permission_classes = [RBACPermission]
    required_permission = "accounts.view_auditlog"

    @extend_schema(responses=OpenApiTypes.OBJECT)
    def get(self, request: Request) -> Response:
        return Response(list_audit_logs(limit=100), status=status.HTTP_200_OK)


class AdminFeatureFlagView(APIView):
    permission_classes = [RBACPermission]
    required_permission = "accounts.manage_featureflag"

    @extend_schema(responses=OpenApiTypes.OBJECT)
    def get(self, request: Request) -> Response:
        return Response(list_flags(), status=status.HTTP_200_OK)

    @extend_schema(request=OpenApiTypes.OBJECT, responses=OpenApiTypes.OBJECT)
    @transaction.atomic
    def patch(self, request: Request) -> Response:
        name = str(request.data.get("name", "")).strip()
        if not name or "enabled" not in request.data:
            return Response(
                {"detail": "Both 'name' and 'enabled' are required."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        old_state = is_flag_enabled(name)
        flag = set_flag(name, bool(request.data["enabled"]))
        record_audit_event(
            action="update",
            model_name="common.FeatureFlag",
            object_id=flag.name,
            actor=request.user,
            old_values={"enabled": old_state},
            new_values={"enabled": flag.enabled},
            ip_address=get_client_ip(request),
            user_agent=request.META.get("HTTP_USER_AGENT", ""),
        )
        return Response(
            {"name": flag.name, "enabled": flag.enabled, "description": flag.description},
            status=status.HTTP_200_OK,
        )
