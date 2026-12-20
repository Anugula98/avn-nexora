"""Print queue for the Windows print agent (docs/abms/print_agent_threat_model.md, design A).

The agent *asks the server* for work over HTTPS; nothing connects to the shop PC. Names avoid the
3D-printing apps: ``LabelPrinter`` is a label printer, not ``manufacturing.Printer``.
"""

from __future__ import annotations

import hashlib
from typing import Any

from django.conf import settings
from django.db import models
from django.db.models import Q

from common.db_constraints import positive


class PrintAgent(models.Model):
    STATUS_PENDING = "pending"
    STATUS_ACTIVE = "active"
    STATUS_REVOKED = "revoked"
    STATUSES = [
        (STATUS_PENDING, "Waiting for enrolment"),
        (STATUS_ACTIVE, "Active"),
        (STATUS_REVOKED, "Revoked"),
    ]

    name = models.CharField(max_length=120)
    status = models.CharField(
        max_length=16, choices=STATUSES, default=STATUS_PENDING, db_index=True
    )
    # Raw Ed25519 public key, base64. The private key never leaves the shop PC.
    public_key = models.CharField(max_length=64, blank=True, default="")
    # Only a hash of the one-time enrolment code is kept.
    enrolment_code_hash = models.CharField(max_length=64, blank=True, default="", db_index=True)
    enrolment_expires_at = models.DateTimeField(null=True, blank=True)
    agent_version = models.CharField(max_length=40, blank=True, default="")
    last_seen_at = models.DateTimeField(null=True, blank=True)
    revoked_at = models.DateTimeField(null=True, blank=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at", "-id"]
        constraints = [
            models.CheckConstraint(
                condition=~Q(status="active") | ~Q(public_key=""),
                name="printagent_active_has_key",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.name} ({self.status})"


class AgentNonce(models.Model):
    """Every request nonce an agent used. A repeated one is a replay and is refused."""

    agent = models.ForeignKey(PrintAgent, on_delete=models.CASCADE, related_name="nonces")
    nonce = models.CharField(max_length=64)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["agent", "nonce"], name="agentnonce_unique")]
        indexes = [models.Index(fields=["agent", "created_at"], name="agentnonce_age")]


class LabelPrinter(models.Model):
    DPIS = [(203, "203 dpi"), (300, "300 dpi"), (600, "600 dpi")]

    code = models.SlugField(max_length=48, unique=True)
    name = models.CharField(max_length=120)
    # The printer's name in Windows (its print queue). The agent only prints to this.
    windows_queue = models.CharField(max_length=120)
    dpi = models.PositiveIntegerField(choices=DPIS, default=203)
    media_width_mm = models.DecimalField(max_digits=6, decimal_places=2)
    agent = models.ForeignKey(
        PrintAgent, null=True, blank=True, on_delete=models.SET_NULL, related_name="printers"
    )
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["code"]
        constraints = [*positive("lblprinter", "media_width_mm")]

    def __str__(self) -> str:
        return f"{self.name} ({self.code})"


class PrintTask(models.Model):
    """One signed print order for one printer. The ZPL is fixed when it is queued."""

    QUEUED, SENT, PRINTED, FAILED, EXPIRED, CANCELLED = (
        "queued",
        "sent",
        "printed",
        "failed",
        "expired",
        "cancelled",
    )
    STATUSES = [(s, s.capitalize()) for s in (QUEUED, SENT, PRINTED, FAILED, EXPIRED, CANCELLED)]
    # No agent will take these again, so their script may be cleared after a while (retention).
    FINISHED = (PRINTED, FAILED, EXPIRED, CANCELLED)

    label_job_id = models.PositiveBigIntegerField(db_index=True)
    printer = models.ForeignKey(LabelPrinter, on_delete=models.PROTECT, related_name="tasks")
    status = models.CharField(max_length=12, choices=STATUSES, default=QUEUED, db_index=True)
    dpi = models.PositiveIntegerField()
    zpl = models.TextField()
    zpl_sha256 = models.CharField(max_length=64)
    signature = models.CharField(max_length=128, blank=True, default="")
    expires_at = models.DateTimeField()
    sent_at = models.DateTimeField(null=True, blank=True)
    finished_at = models.DateTimeField(null=True, blank=True)
    error = models.CharField(max_length=255, blank=True, default="")
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at", "-id"]
        indexes = [models.Index(fields=["printer", "status"], name="printtask_printer_status")]

    def save(self, *args: Any, **kwargs: Any) -> None:
        if not self._state.adding:
            stored = type(self).objects.only("zpl_sha256", "signature", "status").get(pk=self.pk)
            # The signature names the task id, so it is set once, right after the first save.
            signature_ok = stored.signature in ("", self.signature)
            if stored.zpl_sha256 != self.zpl_sha256 or not signature_ok:
                raise PermissionError("A queued print order cannot change what it prints.")
            update_fields = kwargs.get("update_fields")
            if update_fields is None or "zpl" in update_fields:
                self._check_script(stored.status)
        super().save(*args, **kwargs)

    def _check_script(self, stored_status: str) -> None:
        """The script always matches its hash, except that a finished order may drop it."""
        if hashlib.sha256(self.zpl.encode()).hexdigest() == self.zpl_sha256:
            return
        if self.zpl == "" and stored_status in self.FINISHED and self.status in self.FINISHED:
            return
        raise PermissionError(
            "A print order's script can only be cleared, and only once the order is finished."
        )

    def delete(self, *args: Any, **kwargs: Any) -> tuple[int, dict[str, int]]:
        raise PermissionError("Print orders are kept as a record.")
