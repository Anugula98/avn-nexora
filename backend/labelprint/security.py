"""Signing and request checks for the print agent.

* The server signs every print order (Ed25519). The agent has the public key and refuses an
  order that is unsigned, expired or not for its printer.
* The agent signs every request it makes. The server checks the signature, a 5 minute time window
  and a never-repeated nonce, so a captured request cannot be replayed.
"""

from __future__ import annotations

import base64
import binascii
import hashlib
import re
import secrets
import time
from datetime import UTC, timedelta
from typing import Any

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import (
    Ed25519PrivateKey,
    Ed25519PublicKey,
)
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat
from django.conf import settings
from django.db import IntegrityError, transaction
from django.utils import timezone
from rest_framework.permissions import BasePermission
from rest_framework.request import Request

from labelprint.models import AgentNonce, PrintAgent, PrintTask

REQUEST_WINDOW_SECONDS = 300
NONCE_KEEP = timedelta(hours=1)
_NONCE = re.compile(r"^[A-Za-z0-9_-]{16,64}$")
CODE_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"  # no 0/O/1/I


class SigningNotConfiguredError(RuntimeError):
    """LABEL_JOB_SIGNING_KEY is not set, so no print order can be signed."""


class AgentAuthError(Exception):
    pass


def _b64(data: bytes) -> str:
    return base64.b64encode(data).decode("ascii")


def _unb64(text: str, length: int | None = None) -> bytes:
    try:
        raw = base64.b64decode(text, validate=True)
    except (binascii.Error, ValueError) as exc:
        raise ValueError("not valid base64") from exc
    if length is not None and len(raw) != length:
        raise ValueError(f"expected {length} bytes")
    return raw


def signing_key() -> Ed25519PrivateKey:
    seed = getattr(settings, "LABEL_JOB_SIGNING_KEY", "")
    if not seed:
        raise SigningNotConfiguredError(
            "Print orders cannot be signed: set LABEL_JOB_SIGNING_KEY (see docs/abms)."
        )
    try:
        return Ed25519PrivateKey.from_private_bytes(_unb64(seed, 32))
    except ValueError as exc:
        raise SigningNotConfiguredError(
            "LABEL_JOB_SIGNING_KEY must be 32 bytes in base64."
        ) from exc


def server_public_key() -> str:
    raw = signing_key().public_key().public_bytes(Encoding.Raw, PublicFormat.Raw)
    return _b64(raw)


def new_signing_seed() -> str:
    """A fresh key for LABEL_JOB_SIGNING_KEY: ``python manage.py make_label_signing_key``."""
    return _b64(secrets.token_bytes(32))


def sha256_hex(data: bytes | str) -> str:
    return hashlib.sha256(data.encode() if isinstance(data, str) else data).hexdigest()


def task_message(
    *,
    task_id: int,
    printer_code: str,
    windows_queue: str,
    dpi: int,
    expires_at: Any,
    zpl_sha256: str,
) -> bytes:
    """The exact bytes the server signs and the agent verifies. Do not change without a new tag."""
    stamp = expires_at.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
    return "\n".join(
        ["avn-print-v1", str(task_id), printer_code, windows_queue, str(dpi), stamp, zpl_sha256]
    ).encode()


def sign_task_message(message: bytes) -> str:
    return _b64(signing_key().sign(message))


def request_message(method: str, full_path: str, timestamp: str, nonce: str, body: bytes) -> bytes:
    return "\n".join(
        ["avn-agent-v1", method.upper(), full_path, timestamp, nonce, sha256_hex(body)]
    ).encode()


def public_key_is_valid(text: str) -> bool:
    try:
        Ed25519PublicKey.from_public_bytes(_unb64(text, 32))
    except ValueError:
        return False
    return True


def verify_agent_request(request: Request) -> PrintAgent:
    """Return the agent that signed this request, or raise ``AgentAuthError``."""
    meta = request.META
    try:
        agent_id = int(meta.get("HTTP_X_AGENT_ID", ""))
        timestamp = meta.get("HTTP_X_AGENT_TIMESTAMP", "")
        nonce = meta.get("HTTP_X_AGENT_NONCE", "")
        signature = _unb64(meta.get("HTTP_X_AGENT_SIGNATURE", ""), 64)
        sent_at = int(timestamp)
    except ValueError as exc:
        raise AgentAuthError("Missing or malformed agent headers.") from exc
    if not _NONCE.match(nonce):
        raise AgentAuthError("Bad nonce.")
    if abs(time.time() - sent_at) > REQUEST_WINDOW_SECONDS:
        raise AgentAuthError("Request is too old or the PC clock is wrong.")
    agent = PrintAgent.objects.filter(pk=agent_id, status=PrintAgent.STATUS_ACTIVE).first()
    if agent is None:
        raise AgentAuthError("Unknown or revoked agent.")
    body = request._request.body  # noqa: SLF001 (read once; DRF re-reads it from the cache)
    message = request_message(
        request.method or "GET", request.get_full_path(), timestamp, nonce, body
    )
    try:
        Ed25519PublicKey.from_public_bytes(_unb64(agent.public_key, 32)).verify(signature, message)
    except (InvalidSignature, ValueError) as exc:
        raise AgentAuthError("Bad signature.") from exc
    try:
        with transaction.atomic():
            AgentNonce.objects.create(agent=agent, nonce=nonce)
    except IntegrityError as exc:
        raise AgentAuthError("This request was already used.") from exc
    with transaction.atomic():
        AgentNonce.objects.filter(agent=agent, created_at__lt=timezone.now() - NONCE_KEEP).delete()
        PrintAgent.objects.filter(pk=agent.pk).update(last_seen_at=timezone.now())
    return agent


class IsSignedAgent(BasePermission):
    """Allows a request only if it carries a valid agent signature. Sets ``request.agent``."""

    message = "A valid agent signature is required."

    def has_permission(self, request: Request, view: Any) -> bool:
        try:
            request.agent = verify_agent_request(request)  # type: ignore[attr-defined]
        except AgentAuthError as exc:
            self.message = str(exc)
            return False
        return True


def task_signature_for(task: PrintTask) -> str:
    return sign_task_message(
        task_message(
            task_id=task.pk,
            printer_code=task.printer.code,
            windows_queue=task.printer.windows_queue,
            dpi=task.dpi,
            expires_at=task.expires_at,
            zpl_sha256=task.zpl_sha256,
        )
    )
