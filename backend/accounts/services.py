from __future__ import annotations

import logging
import time
from typing import Any

import pyotp
from django.conf import settings
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.tokens import default_token_generator
from django.core import signing
from django.core.exceptions import ValidationError
from django.db import DatabaseError, transaction
from django.db.models import Q, QuerySet
from django.http import HttpRequest
from django.utils import timezone
from django.utils.encoding import force_bytes, force_str
from django.utils.http import urlsafe_base64_decode, urlsafe_base64_encode
from pyotp.utils import strings_equal
from rest_framework import status
from rest_framework.exceptions import APIException, AuthenticationFailed

from accounts.models import Address, User
from accounts.rbac import ALL_ROLES, ROLE_CUSTOMER, role_group, user_requires_mfa
from audit.services import record_audit_event
from common.services import is_enabled as is_flag_enabled
from notifications.design import html_email
from notifications.events import notify_customer, queue_email
from notifications.models import EmailTemplate
from notifications.services import send_email

logger = logging.getLogger(__name__)

EMAIL_VERIFY_SALT = "accounts.email_verify"
EMAIL_VERIFY_MAX_AGE_SECONDS = 86400
TOTP_STEP_SECONDS = 30
INVALID_TOTP_MESSAGE = (
    "Invalid TOTP verification code. Each code works once: if you just used this one, "
    "wait for the next."
)


class MailUnavailableError(APIException):
    """The mail server did not answer. The API turns this into a 503 and undoes the change."""

    status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    default_detail = (
        "We could not send the confirmation email, so no account was created. "
        "Please try again in a few minutes."
    )
    default_code = "mail_unavailable"


def _user_snapshot(user: User) -> dict[str, Any]:
    return {
        "email": user.email,
        "full_name": user.full_name,
        "phone": user.phone,
        "is_email_verified": user.is_email_verified,
        "mfa_enabled": user.mfa_enabled,
        "is_active": user.is_active,
        "roles": list(user.groups.values_list("name", flat=True)),
    }


def _address_snapshot(addr: Address) -> dict[str, Any]:
    return {
        "label": addr.label,
        "recipient_name": addr.recipient_name,
        "phone": addr.phone,
        "line1": addr.line1,
        "line2": addr.line2,
        "city": addr.city,
        "state": addr.state,
        "pin_code": addr.pin_code,
        "is_default": addr.is_default,
    }


def generate_email_verification_token(user: User) -> str:
    return signing.dumps({"user_id": user.pk, "email": user.email}, salt=EMAIL_VERIFY_SALT)


def _send_verification_email(user: User) -> str:
    """Send the link that confirms the address. Raises OSError when the mail server fails."""
    token = generate_email_verification_token(user)
    verify_url = f"{settings.FRONTEND_URL}/verify-email?token={token}"
    subject = "Verify your AVN Nexora email"
    words = (
        "Welcome to AVN Nexora. Imagine. Print. Create.\n\n"
        "Please confirm that this is your email address. The link works for 24 hours.\n\n"
        f"Verify my email: {verify_url}\n\n"
        "If you did not open an account with us, you can ignore this email."
    )
    send_email(
        recipient=user.email,
        subject=subject,
        message=f"{words}\n\nToken: {token}",
        html=html_email(event_key="", subject=subject, body=words),
    )
    return token


def resend_verification_email(*, email: str) -> None:
    """Send the link again if this address has an account that still waits for it.

    The caller answers the same in every case, so a stranger learns nothing about the address.
    """
    user = User.objects.filter(
        email=email.strip().lower(), is_active=True, is_email_verified=False
    ).first()
    if user is None:
        return
    try:
        _send_verification_email(user)
    except OSError:  # includes every smtplib error
        logger.exception("Could not send the verification email again")


@transaction.atomic
def register_user(
    *,
    email: str,
    password: str,
    full_name: str = "",
    phone: str = "",
    ip_address: str | None = None,
    user_agent: str = "",
) -> tuple[User, str]:
    """Register a new Customer user, send verification email, and record audit log."""
    customer_group = role_group(ROLE_CUSTOMER)
    user = User.objects.create_user(
        email=email,
        password=password,
        full_name=full_name,
        phone=phone,
        is_email_verified=False,
    )
    user.groups.add(customer_group)

    try:
        token = _send_verification_email(user)
    except OSError as exc:  # includes every smtplib error
        logger.exception("Could not send the verification email")
        raise MailUnavailableError from exc

    record_audit_event(
        action="create",
        model_name="accounts.User",
        object_id=str(user.pk),
        actor=user,
        actor_email=user.email,
        old_values={},
        new_values=_user_snapshot(user),
        ip_address=ip_address,
        user_agent=user_agent,
    )
    return user, token


@transaction.atomic
def verify_email_token(
    *,
    token: str,
    ip_address: str | None = None,
    user_agent: str = "",
) -> User:
    """Verify signed email token and mark the user as email-verified."""
    try:
        payload = signing.loads(token, salt=EMAIL_VERIFY_SALT, max_age=EMAIL_VERIFY_MAX_AGE_SECONDS)
    except signing.BadSignature as exc:
        raise ValidationError("Invalid or expired verification token.") from exc

    user = User.objects.filter(pk=payload.get("user_id"), email=payload.get("email")).first()
    if user is None:
        raise ValidationError("User not found for verification token.")

    if not user.is_email_verified:
        from orders.services import attach_guest_orders

        old_values = _user_snapshot(user)
        user.is_email_verified = True
        user.save(update_fields=["is_email_verified"])
        # Guest orders with this address join the account now that the customer owns it.
        setattr(user, "guest_orders_added", attach_guest_orders(user=user))  # noqa: B010
        notify_customer(EmailTemplate.EVENT_WELCOME, user.email, customer_name=user.full_name)
        record_audit_event(
            action="update",
            model_name="accounts.User",
            object_id=str(user.pk),
            actor=user,
            actor_email=user.email,
            old_values=old_values,
            new_values=_user_snapshot(user),
            ip_address=ip_address,
            user_agent=user_agent,
        )
    return user


def authenticate_and_login(
    *,
    request: HttpRequest,
    email: str,
    password: str,
    totp_code: str = "",
    ip_address: str | None = None,
    user_agent: str = "",
) -> User:
    """Authenticate user credentials, enforce verification & optional TOTP MFA, and log in."""
    normalized_email = email.strip().lower()
    user = authenticate(request, username=normalized_email, password=password)

    if user is None or not isinstance(user, User):
        record_audit_event(  # transaction-ok: a rejected login must stay on record
            action="login_failed",
            model_name="accounts.User",
            actor_email=normalized_email,
            new_values={"reason": "invalid_credentials"},
            ip_address=ip_address,
            user_agent=user_agent,
        )
        raise ValidationError("Invalid email or password.")

    if not user.is_active:
        raise ValidationError("This account is disabled.")

    if not user.is_email_verified:
        raise ValidationError(
            "Please verify your email address before logging in.", code="email_not_verified"
        )

    if user_requires_mfa(user) and not user.mfa_enabled:
        record_audit_event(  # transaction-ok: a rejected login must stay on record
            action="login_failed",
            model_name="accounts.User",
            object_id=str(user.pk),
            actor=user,
            actor_email=user.email,
            new_values={"reason": "mfa_enrollment_required"},
            ip_address=ip_address,
            user_agent=user_agent,
        )
        raise ValidationError(
            "MFA enrollment is required for staff roles handling money or customer data. "
            "Sign in to the admin site once to set it up."
        )

    mfa_enforced = user.mfa_enabled or (is_flag_enabled("mfa_required") and bool(user.mfa_secret))
    if mfa_enforced:
        if not use_totp_code(user, totp_code):
            record_audit_event(  # transaction-ok: a rejected login must stay on record
                action="login_failed",
                model_name="accounts.User",
                object_id=str(user.pk),
                actor=user,
                actor_email=user.email,
                new_values={"reason": "invalid_mfa"},
                ip_address=ip_address,
                user_agent=user_agent,
            )
            raise ValidationError(
                "Valid TOTP MFA code is required. Each code works once: if you just used "
                "this one, wait for the next.",
                code="mfa_invalid" if totp_code.strip() else "mfa_required",
            )

    pre_login_session_key = request.session.session_key if hasattr(request, "session") else None
    login(request, user)
    if mfa_enforced:
        from accounts.two_step import mark_done

        mark_done(request)
    if pre_login_session_key:
        from cart.services import merge_guest_cart
        from printing.services import claim_guest_model_files

        merge_guest_cart(session_key=pre_login_session_key, user_id=user.pk)
        claim_guest_model_files(session_key=pre_login_session_key, user_id=user.pk)
    record_audit_event(  # transaction-ok: a rejected login must stay on record
        action="login",
        model_name="accounts.User",
        object_id=str(user.pk),
        actor=user,
        actor_email=user.email,
        ip_address=ip_address,
        user_agent=user_agent,
    )
    return user


def logout_user(
    *,
    request: HttpRequest,
    ip_address: str | None = None,
    user_agent: str = "",
) -> None:
    """Record logout audit event and clear the session."""
    user = request.user
    if getattr(user, "is_authenticated", False):
        record_audit_event(  # transaction-ok: the only write
            action="logout",
            model_name="accounts.User",
            object_id=str(user.pk),
            actor=user,
            actor_email=getattr(user, "email", ""),
            ip_address=ip_address,
            user_agent=user_agent,
        )
    logout(request)


@transaction.atomic
def update_profile(
    *,
    user: User,
    data: dict[str, Any],
    actor: User | None = None,
    ip_address: str | None = None,
    user_agent: str = "",
) -> User:
    """Update user profile fields and record old/new audit snapshot."""
    old_values = _user_snapshot(user)
    changed_fields: list[str] = []
    for field in ("full_name", "phone"):
        if field in data:
            setattr(user, field, data[field])
            changed_fields.append(field)
    if changed_fields:
        user.save(update_fields=changed_fields)
        record_audit_event(
            action="update",
            model_name="accounts.User",
            object_id=str(user.pk),
            actor=actor or user,
            actor_email=(actor or user).email,
            old_values=old_values,
            new_values=_user_snapshot(user),
            ip_address=ip_address,
            user_agent=user_agent,
        )
    return user


def request_password_reset(*, email: str) -> tuple[str, str] | None:
    """Send password reset email if the user exists."""
    normalized = email.strip().lower()
    user = User.objects.filter(email=normalized, is_active=True).first()
    if user is None:
        return None
    uid = urlsafe_base64_encode(force_bytes(user.pk))
    token = default_token_generator.make_token(user)
    reset_url = f"{settings.FRONTEND_URL}/reset-password?uid={uid}&token={token}"
    subject = "Reset your AVN Nexora password"
    words = (
        "Somebody, hopefully you, asked for a new password for your account.\n\n"
        f"Choose a new password: {reset_url}\n\n"
        "If it was not you, ignore this email. Your password stays as it is."
    )
    try:
        send_email(
            recipient=user.email,
            subject=subject,
            message=f"{words}\n\nUID: {uid}\nToken: {token}",
            html=html_email(event_key="", subject=subject, body=words),
        )
    except OSError:
        # Not shown to the visitor: an error only for known addresses would reveal who has one.
        logger.exception("Could not send the password reset email")
    return uid, token


@transaction.atomic
def confirm_password_reset(
    *,
    uid: str,
    token: str,
    new_password: str,
    ip_address: str | None = None,
    user_agent: str = "",
) -> User:
    """Validate reset token and update user password."""
    try:
        user_id = force_str(urlsafe_base64_decode(uid))
        user = User.objects.get(pk=user_id)
    except (ValueError, TypeError, OverflowError, User.DoesNotExist) as exc:
        raise ValidationError("Invalid password reset link.") from exc

    if not default_token_generator.check_token(user, token):
        raise ValidationError("Invalid or expired password reset token.")

    old_values = _user_snapshot(user)
    user.set_password(new_password)
    user.save(update_fields=["password"])
    record_audit_event(
        action="update",
        model_name="accounts.User",
        object_id=str(user.pk),
        actor=user,
        actor_email=user.email,
        old_values=old_values,
        new_values={**_user_snapshot(user), "password_reset": True},
        ip_address=ip_address,
        user_agent=user_agent,
    )
    queue_email(
        recipients=[user.email],
        subject="Your AVN Nexora password was changed",
        body=(
            "The password of your account was changed just now.\n\n"
            "If it was not you, choose a new password at once and reply to this email.\n\n"
            f"Choose a new password: {settings.FRONTEND_URL}/forgot-password"
        ),
    )
    return user


def _current_totp_step() -> int:
    return int(time.time()) // TOTP_STEP_SECONDS


def use_totp_code(user: User, code: str) -> bool:
    """Accept a code once. The code before and after the current one allow for clock drift."""
    if not user.mfa_secret or not code:
        return False
    totp = pyotp.TOTP(user.mfa_secret, interval=TOTP_STEP_SECONDS)
    now = _current_totp_step()
    step = next(
        (s for s in (now + 1, now, now - 1) if strings_equal(code, totp.generate_otp(s))), None
    )
    if step is None:
        return False
    # One statement checks and records, so two requests at once cannot both use the code.
    used = User.objects.filter(
        Q(mfa_last_used_step__isnull=True) | Q(mfa_last_used_step__lt=step),
        pk=user.pk,
        mfa_secret=user.mfa_secret,
    ).update(mfa_last_used_step=step)
    if used:
        user.mfa_last_used_step = step
    return bool(used)


def setup_mfa(user: User) -> dict[str, str]:
    """Generate a new TOTP secret and provisioning URI for the user."""
    if user.mfa_enabled:
        # Otherwise an open session would be enough to replace the second step.
        raise ValidationError("Two-step login is already on. Turn it off with a code first.")
    secret = pyotp.random_base32()
    user.mfa_secret = secret
    user.mfa_last_used_step = None  # codes of the old secret no longer work at all
    user.save(update_fields=["mfa_secret", "mfa_last_used_step"])
    return {"secret": secret, "provisioning_uri": totp_app_link(user, secret)}


def totp_app_link(user: User, secret: str) -> str:
    return str(pyotp.TOTP(secret).provisioning_uri(name=user.email, issuer_name="AVN Nexora"))


def finish_two_step_login(
    *,
    user: User,
    code: str,
    new_secret: str = "",
    ip_address: str | None = None,
    user_agent: str = "",
) -> None:
    """The second step after a password. ``new_secret`` sets two-step login up with this code."""
    with transaction.atomic():
        locked = User.objects.select_for_update().get(pk=user.pk)
        accepted = True
        if new_secret:
            if locked.mfa_enabled and locked.mfa_secret:
                raise ValidationError("Two-step login was set up just now. Reload this page.")
            old_values = _user_snapshot(locked)
            locked.mfa_secret, locked.mfa_last_used_step = new_secret, None
            locked.save(update_fields=["mfa_secret", "mfa_last_used_step"])
            accepted = use_totp_code(locked, code)
            if accepted:
                locked.mfa_enabled = True
                locked.save(update_fields=["mfa_enabled"])
                record_audit_event(
                    action="update",
                    model_name="accounts.User",
                    object_id=str(user.pk),
                    actor=user,
                    actor_email=user.email,
                    old_values=old_values,
                    new_values=_user_snapshot(locked),
                    ip_address=ip_address,
                    user_agent=user_agent,
                )
            else:
                transaction.set_rollback(True)
        else:
            accepted = use_totp_code(locked, code)
    record_audit_event(  # transaction-ok: a rejected login must stay on record
        action="login" if accepted else "login_failed",
        model_name="accounts.User",
        object_id=str(user.pk),
        actor=user,
        actor_email=user.email,
        new_values=None if accepted else {"reason": "invalid_mfa"},
        ip_address=ip_address,
        user_agent=user_agent,
    )
    if not accepted:
        raise ValidationError(INVALID_TOTP_MESSAGE)


@transaction.atomic
def reset_mfa(*, user: User) -> None:
    """Turn two-step login off, for someone who lost their phone (server command only)."""
    old_values = _user_snapshot(user)
    user.mfa_enabled, user.mfa_secret, user.mfa_last_used_step = False, "", None
    user.save(update_fields=["mfa_enabled", "mfa_secret", "mfa_last_used_step"])
    record_audit_event(
        action="update",
        model_name="accounts.User",
        object_id=str(user.pk),
        actor_email="reset_two_step command",
        old_values=old_values,
        new_values=_user_snapshot(user),
    )


@transaction.atomic
def enable_mfa(
    *,
    user: User,
    code: str,
    ip_address: str | None = None,
    user_agent: str = "",
) -> User:
    """Verify TOTP code and enable MFA for the user."""
    if not use_totp_code(user, code):
        raise ValidationError(INVALID_TOTP_MESSAGE)
    old_values = _user_snapshot(user)
    user.mfa_enabled = True
    user.save(update_fields=["mfa_enabled"])
    record_audit_event(
        action="update",
        model_name="accounts.User",
        object_id=str(user.pk),
        actor=user,
        actor_email=user.email,
        old_values=old_values,
        new_values=_user_snapshot(user),
        ip_address=ip_address,
        user_agent=user_agent,
    )
    return user


@transaction.atomic
def disable_mfa(
    *,
    user: User,
    code: str,
    ip_address: str | None = None,
    user_agent: str = "",
) -> User:
    """Verify TOTP code and disable MFA for the user."""
    if user_requires_mfa(user):
        raise ValidationError("Cannot disable MFA for staff roles handling money or customer data.")
    if not use_totp_code(user, code):
        raise ValidationError(INVALID_TOTP_MESSAGE)
    old_values = _user_snapshot(user)
    user.mfa_enabled = False
    user.mfa_secret = ""
    user.save(update_fields=["mfa_enabled", "mfa_secret"])
    record_audit_event(
        action="update",
        model_name="accounts.User",
        object_id=str(user.pk),
        actor=user,
        actor_email=user.email,
        old_values=old_values,
        new_values=_user_snapshot(user),
        ip_address=ip_address,
        user_agent=user_agent,
    )
    return user


_ADDRESS_FIELDS = ("recipient_name", "phone", "line1", "line2", "city", "state", "pin_code")


def _lock_addresses(user: User) -> QuerySet[Address]:
    """Serialise address changes for one customer, so there is never more than one default."""
    User.objects.select_for_update().get(pk=user.pk)
    return Address.objects.filter(user=user)


@transaction.atomic
def save_address(
    *,
    user: User,
    validated_data: dict[str, Any],
    ip_address: str | None = None,
    user_agent: str = "",
) -> tuple[Address, bool]:
    """Add an address and return (address, created). An exact duplicate is returned, not repeated.

    The first address becomes the default.
    """
    addresses = _lock_addresses(user)
    details = {name: validated_data.get(name, "") for name in _ADDRESS_FIELDS}
    existing = addresses.filter(**details).first()
    if existing is not None:
        if validated_data.get("is_default") and not existing.is_default:
            existing = update_address(
                user=user,
                address=existing,
                validated_data={"is_default": True},
                ip_address=ip_address,
                user_agent=user_agent,
            )
        return existing, False

    is_default = bool(validated_data.get("is_default")) or not addresses.exists()
    if is_default:
        addresses.filter(is_default=True).update(is_default=False)
    address = Address.objects.create(user=user, **{**validated_data, "is_default": is_default})
    record_audit_event(
        action="create",
        model_name="accounts.Address",
        object_id=str(address.pk),
        actor=user,
        actor_email=user.email,
        old_values={},
        new_values=_address_snapshot(address),
        ip_address=ip_address,
        user_agent=user_agent,
    )
    return address, True


@transaction.atomic
def update_address(
    *,
    user: User,
    address: Address,
    validated_data: dict[str, Any],
    ip_address: str | None = None,
    user_agent: str = "",
) -> Address:
    """Change an address. The default can only move to another address, not be switched off."""
    addresses = _lock_addresses(user)
    address = addresses.get(pk=address.pk)
    old_values = _address_snapshot(address)
    changes = {**validated_data}
    if changes.get("is_default"):
        addresses.filter(is_default=True).exclude(pk=address.pk).update(is_default=False)
    else:
        changes.pop("is_default", None)
    for name, value in changes.items():
        setattr(address, name, value)
    address.save()
    record_audit_event(
        action="update",
        model_name="accounts.Address",
        object_id=str(address.pk),
        actor=user,
        actor_email=user.email,
        old_values=old_values,
        new_values=_address_snapshot(address),
        ip_address=ip_address,
        user_agent=user_agent,
    )
    return address


def remember_delivery_address(*, user: Any, address_data: dict[str, str]) -> None:
    """Save the address of a placed order, when the customer asked for it.

    The order already exists, so a problem here is logged and never shown as a failed order.
    """
    if not getattr(user, "is_authenticated", False):
        return
    details = {name: address_data.get(name, "") for name in _ADDRESS_FIELDS}
    try:
        with transaction.atomic():
            save_address(user=user, validated_data=details)
    except (DatabaseError, ValidationError):
        logger.exception("Could not save the delivery address for user %s", user.pk)


@transaction.atomic
def delete_address(
    *,
    user: User,
    address: Address,
    ip_address: str | None = None,
    user_agent: str = "",
) -> None:
    addresses = _lock_addresses(user)
    old_values = _address_snapshot(address)
    address_id = str(address.pk)
    address.delete()
    if address.is_default and (successor := addresses.order_by("-updated_at", "-id").first()):
        successor.is_default = True
        successor.save(update_fields=["is_default"])
    record_audit_event(
        action="delete",
        model_name="accounts.Address",
        object_id=address_id,
        actor=user,
        actor_email=user.email,
        old_values=old_values,
        new_values={},
        ip_address=ip_address,
        user_agent=user_agent,
    )


@transaction.atomic
def admin_create_user(
    *,
    actor: User,
    email: str,
    password: str,
    full_name: str = "",
    phone: str = "",
    role: str = ROLE_CUSTOMER,
    is_email_verified: bool = True,
    ip_address: str | None = None,
    user_agent: str = "",
) -> User:
    """Create a user via admin endpoint with RBAC role assignment and audit log."""
    if role not in ALL_ROLES:
        raise ValidationError(f"Unknown role: {role}")
    group = role_group(role)
    user = User.objects.create_user(
        email=email,
        password=password,
        full_name=full_name,
        phone=phone,
        is_email_verified=is_email_verified,
    )
    user.groups.add(group)
    record_audit_event(
        action="create",
        model_name="accounts.User",
        object_id=str(user.pk),
        actor=actor,
        actor_email=actor.email,
        old_values={},
        new_values=_user_snapshot(user),
        ip_address=ip_address,
        user_agent=user_agent,
    )
    return user


@transaction.atomic
def admin_update_user(
    *,
    actor: User,
    target: User,
    data: dict[str, Any],
    ip_address: str | None = None,
    user_agent: str = "",
) -> User:
    """Update a user via admin endpoint and record old/new audit values."""
    old_values = _user_snapshot(target)
    changed_fields: list[str] = []
    for field in ("full_name", "phone", "is_active"):
        if field in data:
            setattr(target, field, data[field])
            changed_fields.append(field)
    if changed_fields:
        target.save(update_fields=changed_fields)

    if "role" in data:
        role = data["role"]
        if role not in ALL_ROLES:
            raise ValidationError(f"Unknown role: {role}")
        target.groups.set([role_group(role)])

    record_audit_event(
        action="update",
        model_name="accounts.User",
        object_id=str(target.pk),
        actor=actor,
        actor_email=actor.email,
        old_values=old_values,
        new_values=_user_snapshot(target),
        ip_address=ip_address,
        user_agent=user_agent,
    )
    return target


def get_role_emails(role_name: str) -> list[str]:
    """Return active user emails belonging to an RBAC role."""
    return list(
        User.objects.filter(is_active=True, groups__name=role_name).values_list("email", flat=True)
    )


def export_user_data(
    *,
    user: User,
    ip_address: str | None = None,
    user_agent: str = "",
) -> dict[str, Any]:
    """Export personal and transactional data held for a customer account (PROD-091)."""
    from catalog.stock_alerts import alerts_for_email
    from invoices.models import Invoice
    from orders.models import Order
    from printing.models import ModelFile
    from quotations.models import QuoteRequest
    from reviews.services import export_for_user
    from support.models import SupportTicket

    addresses = [
        {
            "id": addr.pk,
            "label": addr.label,
            "recipient_name": addr.recipient_name,
            "phone": addr.phone,
            "line1": addr.line1,
            "line2": addr.line2,
            "city": addr.city,
            "state": addr.state,
            "pin_code": addr.pin_code,
            "is_default": addr.is_default,
        }
        for addr in Address.objects.filter(user=user)
    ]

    user_orders = list(Order.objects.filter(user_id=user.pk).order_by("-created_at"))
    order_ids = [o.pk for o in user_orders]
    orders = [
        {
            "order_number": o.order_number,
            "status": o.status,
            "subtotal_inr": str(o.subtotal_inr),
            "tax_inr": str(o.tax_inr),
            "total_inr": str(o.total_inr),
            "created_at": o.created_at.isoformat(),
        }
        for o in user_orders
    ]

    invoices = [
        {
            "invoice_number": inv.invoice_number,
            "order_id": inv.order_id,
            "total_inr": str(inv.total_inr),
            "tax_inr": str(inv.tax_inr),
            "issued_at": inv.issued_at.isoformat(),
        }
        for inv in Invoice.objects.filter(order_id__in=order_ids).order_by("-issued_at")
    ]

    tickets = [
        {
            "ticket_number": t.ticket_number,
            "subject": t.subject,
            "category": t.category,
            "status": t.status,
            "created_at": t.created_at.isoformat(),
        }
        for t in SupportTicket.objects.filter(customer=user).order_by("-created_at")
    ]

    model_files = [
        {
            "id": str(mf.id),
            "original_name": mf.original_name,
            "format": mf.format,
            "status": mf.status,
            "created_at": mf.created_at.isoformat(),
        }
        for mf in ModelFile.objects.filter(owner=user).order_by("-created_at")
    ]

    quotes = [
        {
            "id": str(q.id),
            "status": q.status,
            "final_total_inr": str(q.final_total_inr) if q.final_total_inr is not None else None,
            "created_at": q.created_at.isoformat(),
        }
        for q in QuoteRequest.objects.filter(customer=user).order_by("-created_at")
    ]

    # Anyone can type an address into "Notify me", so only a verified one is shown its requests.
    stock_alerts = alerts_for_email(user.email) if user.is_email_verified else []

    record_audit_event(  # transaction-ok: the only write
        action="export_user_data",
        model_name="accounts.User",
        object_id=str(user.pk),
        actor=user,
        actor_email=user.email,
        ip_address=ip_address,
        user_agent=user_agent,
    )

    return {
        "exported_at": timezone.now().isoformat(),
        "profile": {
            "id": user.pk,
            "email": user.email,
            "full_name": user.full_name,
            "phone": user.phone,
            "is_email_verified": user.is_email_verified,
            "mfa_enabled": user.mfa_enabled,
            "date_joined": user.date_joined.isoformat(),
        },
        "addresses": addresses,
        "orders": orders,
        "invoices": invoices,
        "support_tickets": tickets,
        "model_files": model_files,
        "quotes": quotes,
        "stock_alerts": stock_alerts,
        **export_for_user(user),
    }


@transaction.atomic
def request_account_deletion(
    *,
    user: User,
    password: str,
    reason: str = "",
    ip_address: str | None = None,
    user_agent: str = "",
) -> dict[str, Any]:
    """Anonymize a customer account and remove non-statutory PII while retaining orders/invoices."""
    import secrets

    if user.is_superuser or user.is_staff:
        raise ValidationError(
            "Staff and superuser accounts must be deactivated by an administrator."
        )
    if not user.check_password(password):
        raise AuthenticationFailed("Invalid password.")

    original_email = user.email
    deleted_addresses, _ = Address.objects.filter(user=user).delete()

    from django.apps import apps

    from catalog.stock_alerts import delete_alerts_for_email
    from reviews.services import delete_for_user

    WishlistItem = apps.get_model("cart", "WishlistItem")

    WishlistItem.objects.filter(user_id=user.pk).delete()
    delete_alerts_for_email(original_email)
    delete_for_user(user)

    anonymized_email = f"deleted-{user.pk}-{secrets.token_hex(4)}@deleted.avnnexora.invalid"
    user.email = anonymized_email
    user.full_name = ""
    user.phone = ""
    user.is_email_verified = False
    user.mfa_enabled = False
    user.mfa_secret = ""
    user.is_active = False
    user.set_unusable_password()
    user.save(
        update_fields=[
            "email",
            "full_name",
            "phone",
            "is_email_verified",
            "mfa_enabled",
            "mfa_secret",
            "is_active",
            "password",
        ]
    )

    record_audit_event(
        action="delete_account",
        model_name="accounts.User",
        object_id=str(user.pk),
        actor=user,
        actor_email=original_email,
        old_values={"email": original_email, "addresses_deleted": deleted_addresses},
        new_values={
            "is_active": False,
            "anonymized": True,
            "reason": reason.strip()[:255],
            "retained_records": ["orders", "invoices", "audit_logs"],
        },
        ip_address=ip_address,
        user_agent=user_agent,
    )

    return {
        "status": "deleted",
        "retained_records": ["orders", "invoices", "audit_logs"],
        "message": (
            "Your account has been deactivated and personal profile/address data erased. "
            "Orders, invoices, and audit logs are retained as required by law."
        ),
    }
