import re
import time

import pyotp
import pytest
from django.contrib.auth.models import Group
from django.core import mail
from django.core.cache import cache
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.test import APIClient, APIRequestFactory
from rest_framework.views import APIView

from accounts.models import User
from accounts.rbac import ALL_ROLES, ROLE_SUPER_ADMIN, RBACPermission, ensure_rbac_groups
from audit.models import AuditLog

pytestmark = pytest.mark.django_db


@pytest.fixture(autouse=True)
def clear_cache() -> None:
    cache.clear()


def _create_user_with_role(email: str, password: str, role_name: str) -> User:
    ensure_rbac_groups()
    user = User.objects.create_user(
        email=email,
        password=password,
        is_email_verified=True,
    )
    group = Group.objects.get(name=role_name)
    user.groups.add(group)
    return user


def test_all_rbac_roles_exist() -> None:
    ensure_rbac_groups()
    group_names = set(Group.objects.values_list("name", flat=True))
    assert set(ALL_ROLES).issubset(group_names)


def test_registration_verify_login_profile_address_logout_flow() -> None:
    client = APIClient()

    # 1. Register
    reg_res = client.post(
        "/api/v1/auth/register/",
        {
            "email": "maker@avnnexora.in",
            "password": "StrongPassword!2026",
            "full_name": "Aarav Patel",
            "phone": "+919876543210",
        },
        format="json",
    )
    assert reg_res.status_code == 201
    assert len(mail.outbox) == 1
    match = re.search(r"Token: (\S+)", str(mail.outbox[0].body))
    assert match is not None
    token = match.group(1)

    # Cannot login before verification
    unverified_login = client.post(
        "/api/v1/auth/login/",
        {"email": "maker@avnnexora.in", "password": "StrongPassword!2026"},
        format="json",
    )
    assert unverified_login.status_code == 400

    # 2. Verify email
    verify_res = client.post("/api/v1/auth/verify-email/", {"token": token}, format="json")
    assert verify_res.status_code == 200

    # 3. Login
    login_res = client.post(
        "/api/v1/auth/login/",
        {"email": "maker@avnnexora.in", "password": "StrongPassword!2026"},
        format="json",
    )
    assert login_res.status_code == 200

    # 4. Update profile
    patch_res = client.patch(
        "/api/v1/auth/me/",
        {"full_name": "Aarav R. Patel"},
        format="json",
    )
    assert patch_res.status_code == 200
    assert patch_res.json()["user"]["full_name"] == "Aarav R. Patel"

    # 5. Saved addresses with 6-digit PIN code validation
    bad_addr = client.post(
        "/api/v1/auth/addresses/",
        {
            "label": "Studio",
            "recipient_name": "Aarav Patel",
            "phone": "9876543210",
            "line1": "12 MG Road",
            "city": "Bengaluru",
            "state": "Karnataka",
            "pin_code": "5600",
        },
        format="json",
    )
    assert bad_addr.status_code == 400

    good_addr = client.post(
        "/api/v1/auth/addresses/",
        {
            "label": "Studio",
            "recipient_name": "Aarav Patel",
            "phone": "9876543210",
            "line1": "12 MG Road",
            "city": "Bengaluru",
            "state": "Karnataka",
            "pin_code": "560001",
            "is_default": True,
        },
        format="json",
    )
    assert good_addr.status_code == 201
    addr_id = good_addr.json()["id"]

    del_addr = client.delete(f"/api/v1/auth/addresses/{addr_id}/")
    assert del_addr.status_code == 204

    # 6. Logout
    logout_res = client.post("/api/v1/auth/logout/")
    assert logout_res.status_code == 200


def test_password_reset_flow() -> None:
    _create_user_with_role("reset@avnnexora.in", "OldPassword!2026", "Customer")
    client = APIClient()
    mail.outbox.clear()

    res = client.post(
        "/api/v1/auth/password-reset/",
        {"email": "reset@avnnexora.in"},
        format="json",
    )
    assert res.status_code == 200
    assert len(mail.outbox) == 1

    uid_match = re.search(r"UID: (\S+)", str(mail.outbox[0].body))
    token_match = re.search(r"Token: (\S+)", str(mail.outbox[0].body))
    assert uid_match and token_match

    confirm_res = client.post(
        "/api/v1/auth/password-reset/confirm/",
        {
            "uid": uid_match.group(1),
            "token": token_match.group(1),
            "new_password": "NewStrongPassword!2026",
        },
        format="json",
    )
    assert confirm_res.status_code == 200

    login_res = client.post(
        "/api/v1/auth/login/",
        {"email": "reset@avnnexora.in", "password": "NewStrongPassword!2026"},
        format="json",
    )
    assert login_res.status_code == 200


def test_totp_mfa_flow() -> None:
    user = _create_user_with_role("mfa@avnnexora.in", "StrongPassword!2026", "Customer")
    client = APIClient()
    client.force_authenticate(user=user)

    setup_res = client.post("/api/v1/auth/mfa/setup/")
    assert setup_res.status_code == 200
    secret = setup_res.json()["secret"]

    code = pyotp.TOTP(secret).now()
    enable_res = client.post("/api/v1/auth/mfa/enable/", {"code": code}, format="json")
    assert enable_res.status_code == 200
    assert enable_res.json()["user"]["mfa_enabled"] is True

    # Logout and verify login requires TOTP code
    client.force_authenticate(user=None)
    fail_login = client.post(
        "/api/v1/auth/login/",
        {"email": "mfa@avnnexora.in", "password": "StrongPassword!2026"},
        format="json",
    )
    assert fail_login.status_code == 400
    assert fail_login.json()["code"] == "mfa_required"

    # The shop learns that a code is needed only after the right password.
    guesses = {"password": "WrongPassword!2026"}, {"totp_code": "000000"}
    codes = [
        client.post(
            "/api/v1/auth/login/",
            {"email": "mfa@avnnexora.in", "password": "StrongPassword!2026", **guess},
            format="json",
        ).json().get("code")
        for guess in guesses
    ]
    assert codes == [None, "mfa_invalid"]

    ok_login = client.post(
        "/api/v1/auth/login/",
        {
            "email": "mfa@avnnexora.in",
            "password": "StrongPassword!2026",
            "totp_code": pyotp.TOTP(secret).at(int(time.time()), 1),  # each code works once
        },
        format="json",
    )
    assert ok_login.status_code == 200


def test_rbac_customer_denied_and_super_admin_allowed_on_admin_endpoints() -> None:
    customer = _create_user_with_role("customer@avnnexora.in", "StrongPassword!2026", "Customer")
    super_admin = _create_user_with_role(
        "superadmin@avnnexora.in", "StrongPassword!2026", ROLE_SUPER_ADMIN
    )

    admin_urls = [
        "/api/v1/admin/users/",
        f"/api/v1/admin/users/{customer.pk}/",
        "/api/v1/admin/audit-logs/",
        "/api/v1/admin/flags/",
    ]

    customer_client = APIClient()
    customer_client.force_authenticate(user=customer)
    for url in admin_urls:
        assert customer_client.get(url).status_code == 403

    admin_client = APIClient()
    admin_client.force_authenticate(user=super_admin)
    for url in admin_urls:
        assert admin_client.get(url).status_code == 200


def test_rbac_default_deny_when_no_permission_declared() -> None:
    class UndeclaredPermissionView(APIView):
        permission_classes = [RBACPermission]

        def get(self, request: Request) -> Response:
            return Response({"ok": True})

    super_admin = _create_user_with_role(
        "admin2@avnnexora.in", "StrongPassword!2026", ROLE_SUPER_ADMIN
    )
    factory = APIRequestFactory()
    request = factory.get("/api/v1/admin/undeclared/")
    request.user = super_admin
    response = UndeclaredPermissionView.as_view()(request)
    assert response.status_code == 403


def test_creating_and_editing_user_writes_audit_log_with_old_and_new_values() -> None:
    super_admin = _create_user_with_role(
        "auditor@avnnexora.in", "StrongPassword!2026", ROLE_SUPER_ADMIN
    )
    client = APIClient()
    client.force_authenticate(user=super_admin)

    create_res = client.post(
        "/api/v1/admin/users/",
        {
            "email": "staff@avnnexora.in",
            "password": "StaffPassword!2026",
            "full_name": "Initial Name",
            "role": "Product Manager",
        },
        format="json",
    )
    assert create_res.status_code == 201
    target_id = str(create_res.json()["id"])

    create_log = AuditLog.objects.filter(
        action=AuditLog.ACTION_CREATE, model_name="accounts.User", object_id=target_id
    ).first()
    assert create_log is not None
    assert create_log.old_values == {}
    assert create_log.new_values["full_name"] == "Initial Name"
    assert create_log.new_values["roles"] == ["Product Manager"]

    patch_res = client.patch(
        f"/api/v1/admin/users/{target_id}/",
        {"full_name": "Updated Name", "role": "Order Manager"},
        format="json",
    )
    assert patch_res.status_code == 200

    update_log = AuditLog.objects.filter(
        action=AuditLog.ACTION_UPDATE, model_name="accounts.User", object_id=target_id
    ).first()
    assert update_log is not None
    assert update_log.old_values["full_name"] == "Initial Name"
    assert update_log.new_values["full_name"] == "Updated Name"
    assert update_log.old_values["roles"] == ["Product Manager"]
    assert update_log.new_values["roles"] == ["Order Manager"]


def test_login_is_rate_limited() -> None:
    _create_user_with_role("ratelimit@avnnexora.in", "StrongPassword!2026", "Customer")
    client = APIClient()

    for _ in range(5):
        res = client.post(
            "/api/v1/auth/login/",
            {"email": "ratelimit@avnnexora.in", "password": "WrongPassword!1"},
            format="json",
        )
        assert res.status_code == 400

    blocked = client.post(
        "/api/v1/auth/login/",
        {"email": "ratelimit@avnnexora.in", "password": "WrongPassword!1"},
        format="json",
    )
    assert blocked.status_code == 429
