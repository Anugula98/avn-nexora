from __future__ import annotations

import base64
import json
import re
import secrets
import time
from datetime import timedelta
from decimal import Decimal

import pytest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey, Ed25519PublicKey
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat
from django.contrib.auth.models import Group
from django.core.cache import cache
from django.utils import timezone
from rest_framework.test import APIClient

from accounts.models import User
from accounts.rbac import ROLE_INVENTORY_MANAGER, ROLE_PRODUCT_MANAGER, ensure_rbac_groups
from catalog.models import Brand, Category, Product, ProductVariant
from common.flags import set_flag
from labelprint import security, services
from labelprint.models import AgentNonce, LabelPrinter, PrintAgent, PrintTask
from labels import services as label_services
from labels.starters import ensure_starter_templates

pytestmark = pytest.mark.django_db


def b64(raw: bytes) -> str:
    return base64.b64encode(raw).decode()


class Agent:
    """A stand-in for the Windows agent: its own key, signed requests, and the checks it makes."""

    def __init__(self, client: APIClient, server_key: str) -> None:
        self.key = Ed25519PrivateKey.generate()
        self.public = b64(self.key.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw))
        self.client, self.server_key, self.id = client, server_key, 0

    def call(
        self,
        method: str,
        path: str,
        body: dict | None = None,
        *,
        nonce=None,
        ts=None,
        sign_path=None,
    ):
        raw = json.dumps(body).encode() if body is not None else b""
        ts = str(int(time.time())) if ts is None else str(ts)
        nonce = nonce or secrets.token_urlsafe(16)
        message = security.request_message(method, sign_path or path, ts, nonce, raw)
        headers = {
            "X-Agent-Id": str(self.id),
            "X-Agent-Timestamp": ts,
            "X-Agent-Nonce": nonce,
            "X-Agent-Signature": b64(self.key.sign(message)),
        }
        return self.client.generic(
            method, path, raw.decode(), content_type="application/json", headers=headers
        )

    def verify(self, task: dict) -> bool:
        """What the real agent does before printing: signature, hash, expiry."""
        message = "\n".join(
            [
                "avn-print-v1",
                str(task["task_id"]),
                task["printer_code"],
                task["windows_queue"],
                str(task["dpi"]),
                task["expires_at"],
                task["zpl_sha256"],
            ]
        ).encode()
        try:
            Ed25519PublicKey.from_public_bytes(base64.b64decode(self.server_key)).verify(
                base64.b64decode(task["signature"]), message
            )
        except Exception:
            return False
        return security.sha256_hex(task["zpl"]) == task["zpl_sha256"]


@pytest.fixture(autouse=True)
def _setup(settings):
    settings.LABEL_JOB_SIGNING_KEY = security.new_signing_seed()
    set_flag("label_management", True)
    cache.clear()


@pytest.fixture
def staff():
    ensure_rbac_groups()
    user = User.objects.create_user(email="pm@example.com", password="x-Strong-pass-1")
    user.groups.add(Group.objects.get(name=ROLE_PRODUCT_MANAGER))
    return user


@pytest.fixture
def staff_client(staff):
    client = APIClient()
    client.force_authenticate(staff)
    return client


@pytest.fixture
def agent(staff_client, staff):
    """An enrolled agent with a 100 mm, 203 dpi printer."""
    made = staff_client.post("/api/v1/labelprint/agents/", {"name": "Counter PC"}, format="json")
    assert made.status_code == 201, made.content
    code = made.json()["enrolment_code"]
    bot = Agent(APIClient(), security.server_public_key())
    res = bot.client.post(
        "/api/v1/labelprint/agent/enrol/",
        {"code": code, "public_key": bot.public, "version": "0.1"},
        format="json",
    )
    assert res.status_code == 201, res.content
    bot.id = res.json()["agent_id"]
    assert res.json()["server_public_key"] == bot.server_key
    staff_client.post(
        "/api/v1/labelprint/printers/",
        {
            "code": "zebra-1",
            "name": "Zebra ZD",
            "windows_queue": "ZDesigner ZD220",
            "dpi": 203,
            "media_width_mm": "100",
            "agent_id": bot.id,
        },
        format="json",
    )
    return bot


@pytest.fixture
def job(staff):
    ensure_starter_templates()
    product = Product.objects.create(
        name="PLA",
        slug="pla",
        product_type="filament",
        brand=Brand.objects.create(name="AVN", slug="avn"),
        category=Category.objects.create(name="F", slug="f"),
    )
    variant = ProductVariant.objects.create(
        product=product,
        sku="PLA-1",
        title="Black",
        price_inr=Decimal("899"),
        mrp_inr=Decimal("999"),
    )
    label_services.assign_barcode(variant_id=variant.pk)
    made, _ = label_services.create_job(
        template_code="mrp-50x30", items=[{"variant_id": variant.pk, "copies": 2}], actor=staff
    )
    return made


def queue(staff_client, job, **extra):
    printer = LabelPrinter.objects.get(code="zebra-1")
    return staff_client.post(
        "/api/v1/labelprint/tasks/",
        {"label_job_id": job.pk, "printer_id": printer.pk, **extra},
        format="json",
    )


# ------------------------------------------------------------------ enrolment
def test_enrolment_code_works_once_and_only_its_hash_is_stored(staff_client) -> None:
    made = staff_client.post("/api/v1/labelprint/agents/", {"name": "PC"}, format="json").json()
    code = made["enrolment_code"]
    stored = PrintAgent.objects.get()
    assert code not in stored.enrolment_code_hash and len(stored.enrolment_code_hash) == 64
    key = b64(
        Ed25519PrivateKey.generate().public_key().public_bytes(Encoding.Raw, PublicFormat.Raw)
    )
    anon = APIClient()
    ok = anon.post(
        "/api/v1/labelprint/agent/enrol/", {"code": code, "public_key": key}, format="json"
    )
    assert ok.status_code == 201
    again = anon.post(
        "/api/v1/labelprint/agent/enrol/", {"code": code, "public_key": key}, format="json"
    )
    assert again.status_code == 400  # single use


def test_enrolment_refuses_expired_codes_bad_keys_and_floods(staff_client) -> None:
    made = staff_client.post("/api/v1/labelprint/agents/", {"name": "PC"}, format="json").json()
    anon = APIClient()
    assert (
        anon.post(
            "/api/v1/labelprint/agent/enrol/",
            {"code": made["enrolment_code"], "public_key": "not-a-key"},
            format="json",
        ).status_code
        == 400
    )
    PrintAgent.objects.update(enrolment_expires_at=timezone.now() - timedelta(minutes=1))
    key = b64(
        Ed25519PrivateKey.generate().public_key().public_bytes(Encoding.Raw, PublicFormat.Raw)
    )
    res = anon.post(
        "/api/v1/labelprint/agent/enrol/",
        {"code": made["enrolment_code"], "public_key": key},
        format="json",
    )
    assert res.status_code == 400
    statuses = [
        anon.post(
            "/api/v1/labelprint/agent/enrol/",
            {"code": "AAAA-BBBB-CCCC", "public_key": key},
            format="json",
        ).status_code
        for _ in range(12)
    ]
    assert 429 in statuses


# ------------------------------------------------------------------ request signatures
def test_unsigned_and_tampered_requests_are_refused(agent) -> None:
    anon = APIClient()
    assert anon.get("/api/v1/labelprint/agent/tasks/").status_code == 403
    path = "/api/v1/labelprint/agent/tasks/"
    assert agent.call("GET", path).status_code == 200
    # A signature made for another path is refused (the path is signed).
    assert agent.call("GET", path, sign_path=path + "?x=1").status_code == 403
    # Another PC's key cannot pose as this agent.
    thief = Agent(APIClient(), agent.server_key)
    thief.id = agent.id
    assert thief.call("GET", path).status_code == 403


def test_replayed_old_and_future_requests_are_refused(agent) -> None:
    path = "/api/v1/labelprint/agent/tasks/"
    nonce = secrets.token_urlsafe(16)
    assert agent.call("GET", path, nonce=nonce).status_code == 200
    assert agent.call("GET", path, nonce=nonce).status_code == 403  # same nonce: replay
    assert AgentNonce.objects.filter(nonce=nonce).count() == 1
    assert agent.call("GET", path, ts=int(time.time()) - 3600).status_code == 403
    assert agent.call("GET", path, ts=int(time.time()) + 3600).status_code == 403


def test_a_revoked_agent_is_cut_off_and_its_waiting_orders_cancelled(
    staff_client, agent, job
) -> None:
    assert queue(staff_client, job).status_code == 201
    revoked = staff_client.post(f"/api/v1/labelprint/agents/{agent.id}/revoke/")
    assert revoked.status_code == 200 and revoked.json()["status"] == "revoked"
    assert agent.call("GET", "/api/v1/labelprint/agent/tasks/").status_code == 403
    assert PrintTask.objects.get().status == PrintTask.CANCELLED


# ------------------------------------------------------------------ queue and delivery
def test_queue_poll_verify_and_report_flow(staff_client, agent, job) -> None:
    res = queue(staff_client, job)
    assert res.status_code == 201, res.content
    polled = agent.call("GET", "/api/v1/labelprint/agent/tasks/").json()
    assert len(polled) == 1 and agent.verify(polled[0])
    assert polled[0]["zpl"].startswith("^XA") and "^PQ2,0,1,N" in polled[0]["zpl"]
    assert polled[0]["windows_queue"] == "ZDesigner ZD220"
    # Delivered once: a second poll (or a restarted agent) gets nothing.
    assert agent.call("GET", "/api/v1/labelprint/agent/tasks/").json() == []
    tid = polled[0]["task_id"]
    done = agent.call(
        "POST", f"/api/v1/labelprint/agent/tasks/{tid}/result/", {"outcome": "printed"}
    )
    assert done.status_code == 200 and done.json()["status"] == "printed"
    again = agent.call(
        "POST", f"/api/v1/labelprint/agent/tasks/{tid}/result/", {"outcome": "printed"}
    )
    assert again.status_code == 200  # repeating the same report is harmless
    wrong = agent.call(
        "POST", f"/api/v1/labelprint/agent/tasks/{tid}/result/", {"outcome": "failed"}
    )
    assert wrong.status_code == 409


def test_a_changed_script_or_signature_is_detected_by_the_agent(staff_client, agent, job) -> None:
    queue(staff_client, job)
    task = agent.call("GET", "/api/v1/labelprint/agent/tasks/").json()[0]
    assert agent.verify(task)
    assert not agent.verify({**task, "zpl": task["zpl"].replace("^XA", "^XA~JR", 1)})
    assert not agent.verify({**task, "printer_code": "other"})
    assert not agent.verify({**task, "expires_at": "2099-01-01T00:00:00Z"})
    assert not agent.verify({**task, "signature": b64(b"x" * 64)})


def test_orders_cannot_be_altered_after_they_are_queued(staff_client, agent, job) -> None:
    queue(staff_client, job)
    task = PrintTask.objects.get()
    task.zpl_sha256 = "0" * 64
    with pytest.raises(PermissionError):
        task.save()
    with pytest.raises(PermissionError):
        task.delete()


def test_expired_orders_are_not_delivered(staff_client, agent, job) -> None:
    queue(staff_client, job)
    PrintTask.objects.update(expires_at=timezone.now() - timedelta(seconds=1))
    assert agent.call("GET", "/api/v1/labelprint/agent/tasks/").json() == []
    assert PrintTask.objects.get().status == PrintTask.EXPIRED


def test_agents_only_get_their_own_printers_orders(staff_client, agent, job) -> None:
    queue(staff_client, job)
    other = Agent(APIClient(), agent.server_key)
    code = staff_client.post("/api/v1/labelprint/agents/", {"name": "Other"}, format="json").json()
    other.client.post(
        "/api/v1/labelprint/agent/enrol/",
        {"code": code["enrolment_code"], "public_key": other.public},
        format="json",
    )
    newest = PrintAgent.objects.order_by("-id").first()
    assert newest is not None
    other.id = newest.pk
    assert other.call("GET", "/api/v1/labelprint/agent/tasks/").json() == []
    tid = PrintTask.objects.get().pk
    assert (
        other.call(
            "POST", f"/api/v1/labelprint/agent/tasks/{tid}/result/", {"outcome": "printed"}
        ).status_code
        == 409
    )


# ------------------------------------------------------------------ queueing rules
def test_queue_rules(staff_client, agent, job, settings) -> None:
    assert queue(staff_client, job).status_code == 201
    dup = queue(staff_client, job)
    assert dup.status_code == 400 and "already waiting" in dup.json()["detail"]
    # The first print logged an event, so printing the job again is a reprint and needs a reason.
    PrintTask.objects.update(status=PrintTask.PRINTED)
    needs = queue(staff_client, job)
    assert needs.status_code == 400 and "reason" in needs.json()["detail"]
    assert queue(staff_client, job, reason="Labels torn on the shelf").status_code == 201
    # Printer media narrower than the label is refused, and a refused order logs no print.
    LabelPrinter.objects.update(media_width_mm=Decimal("40"))
    PrintTask.objects.update(status=PrintTask.PRINTED)
    events_before = job.events.count()
    narrow = queue(staff_client, job, reason="Another try")
    assert narrow.status_code == 400 and "wide" in narrow.json()["detail"]
    assert job.events.count() == events_before
    # No signing key: refused, with an explanation.
    LabelPrinter.objects.update(media_width_mm=Decimal("100"))
    settings.LABEL_JOB_SIGNING_KEY = ""
    nokey = queue(staff_client, job, reason="Another try")
    assert nokey.status_code == 400 and "LABEL_JOB_SIGNING_KEY" in nokey.json()["detail"]


def test_a_dangerous_script_is_refused_even_if_the_generator_were_wrong(
    staff_client, agent, job, monkeypatch
) -> None:
    real = label_services.print_job_by_id

    def tampered(**kw):
        out = real(**kw)
        return label_services.PrintOutput(
            out.content.replace(b"^XZ", b"~JR^XZ"), "zpl", out.label_count, out.warnings
        )

    monkeypatch.setattr(services.label_services, "print_job_by_id", tampered)
    res = queue(staff_client, job)
    assert res.status_code == 400 and "~JR" in res.json()["detail"]
    assert PrintTask.objects.count() == 0 and job.events.count() == 0  # all undone


def test_cancel_only_while_waiting_and_stuck_orders_are_flagged(staff_client, agent, job) -> None:
    tid = queue(staff_client, job).json()["id"]
    assert staff_client.post(f"/api/v1/labelprint/tasks/{tid}/cancel/").status_code == 200
    assert staff_client.post(f"/api/v1/labelprint/tasks/{tid}/cancel/").status_code == 409
    tid = queue(staff_client, job, reason="Retry after cancel").json()["id"]
    agent.call("GET", "/api/v1/labelprint/agent/tasks/")
    PrintTask.objects.filter(pk=tid).update(sent_at=timezone.now() - services.STUCK_AFTER * 2)
    rows = {r["id"]: r for r in staff_client.get("/api/v1/labelprint/tasks/").json()}
    assert rows[tid]["stuck"] is True and rows[tid]["status"] == "sent"


# ------------------------------------------------------------------ permissions
def test_permissions_and_flag(staff, agent, job) -> None:
    inventory = User.objects.create_user(email="inv@example.com", password="x-Strong-pass-1")
    inventory.groups.add(Group.objects.get(name=ROLE_INVENTORY_MANAGER))
    inv = APIClient()
    inv.force_authenticate(inventory)
    assert inv.get("/api/v1/labelprint/printers/").status_code == 200  # may see printers
    assert inv.post("/api/v1/labelprint/agents/", {"name": "x"}, format="json").status_code == 403
    assert inv.post("/api/v1/labelprint/printers/", {}, format="json").status_code == 403
    assert inv.get("/api/v1/labelprint/signing-key/").status_code == 403
    assert queue(inv, job).status_code == 201  # may queue prints
    set_flag("label_management", False)
    assert agent.call("GET", "/api/v1/labelprint/agent/tasks/").status_code == 404
    assert inv.get("/api/v1/labelprint/tasks/").status_code == 404


def test_whoami_is_signed_read_only_and_takes_no_work(staff_client, agent, job) -> None:
    assert APIClient().get("/api/v1/labelprint/agent/whoami/").status_code == 403
    queue(staff_client, job)
    res = agent.call("GET", "/api/v1/labelprint/agent/whoami/")
    assert res.status_code == 200
    body = res.json()
    assert body["agent_id"] == agent.id and body["name"] == "Counter PC"
    assert body["printers"] == [
        {"code": "zebra-1", "windows_queue": "ZDesigner ZD220", "dpi": 203, "is_active": True}
    ]
    assert (
        abs(
            time.time()
            - time.mktime(time.strptime(body["server_time"], "%Y-%m-%dT%H:%M:%SZ"))
            + time.timezone
        )
        < 5
    )  # a UTC clock reading
    assert PrintTask.objects.get().status == PrintTask.QUEUED  # nothing was delivered


# ------------------------------------------------------------------ editing printers
def test_staff_can_edit_every_printer_detail_and_it_is_audited(staff_client, agent) -> None:
    from audit.models import AuditLog

    printer = LabelPrinter.objects.get(code="zebra-1")
    other = staff_client.post("/api/v1/labelprint/agents/", {"name": "Back office"}, format="json")
    assert other.status_code == 201
    res = staff_client.patch(
        f"/api/v1/labelprint/printers/{printer.pk}/",
        {
            "name": "Zebra counter",
            "windows_queue": "  ZDesigner ZD421  ",
            "dpi": 300,
            "media_width_mm": "58.00",
            "agent_id": None,
        },
        format="json",
    )
    assert res.status_code == 200, res.content
    body = res.json()
    assert body["name"] == "Zebra counter"
    assert body["windows_queue"] == "ZDesigner ZD421"
    assert body["dpi"] == 300 and Decimal(body["media_width_mm"]) == Decimal("58")
    assert body["agent_id"] is None and body["code"] == "zebra-1"
    log = AuditLog.objects.filter(action="label_printer_updated").latest("pk")
    assert log.new_values["dpi"] == "300"


def test_printer_edits_are_validated_with_messages_per_field(staff_client, agent) -> None:
    printer = LabelPrinter.objects.get(code="zebra-1")
    url = f"/api/v1/labelprint/printers/{printer.pk}/"
    bad = staff_client.patch(
        url,
        {"name": "", "dpi": 150, "media_width_mm": "0", "agent_id": 999999},
        format="json",
    )
    assert bad.status_code == 400
    assert set(bad.json()) == {"name", "dpi", "media_width_mm", "agent_id"}
    revoked = PrintAgent.objects.create(name="Old PC", status=PrintAgent.STATUS_REVOKED)
    refused = staff_client.patch(url, {"agent_id": revoked.pk}, format="json")
    assert refused.status_code == 400 and "revoked" in refused.json()["detail"]
    printer.refresh_from_db()
    assert printer.name == "Zebra ZD" and printer.agent_id == agent.id


def test_a_width_the_database_refuses_answers_400_not_500(staff, agent) -> None:
    printer = LabelPrinter.objects.get(code="zebra-1")
    with pytest.raises(services.PrintQueueError):
        services.update_printer(
            printer=printer, changes={"media_width_mm": Decimal("-1")}, actor=staff
        )
    printer.refresh_from_db()
    assert printer.media_width_mm == Decimal("100")


def test_printing_staff_cannot_edit_printers(agent) -> None:
    ensure_rbac_groups()
    inv = User.objects.create_user(email="inv@example.com", password="x-Strong-pass-1")
    inv.groups.add(Group.objects.get(name=ROLE_INVENTORY_MANAGER))
    client = APIClient()
    client.force_authenticate(inv)
    printer = LabelPrinter.objects.get(code="zebra-1")
    res = client.patch(f"/api/v1/labelprint/printers/{printer.pk}/", {"name": "x"}, format="json")
    assert res.status_code == 403


# ------------------------------------------------------------------ retention
def _finish_waiting(agent, *, days_ago: int) -> PrintTask:
    polled = agent.call("GET", "/api/v1/labelprint/agent/tasks/").json()
    tid = polled[0]["task_id"]
    agent.call("POST", f"/api/v1/labelprint/agent/tasks/{tid}/result/", {"outcome": "printed"})
    PrintTask.objects.filter(pk=tid).update(finished_at=timezone.now() - timedelta(days=days_ago))
    return PrintTask.objects.get(pk=tid)


def _finished_task(staff_client, agent, job, *, days_ago: int) -> PrintTask:
    assert queue(staff_client, job, reason="Retention test run").status_code == 201
    return _finish_waiting(agent, days_ago=days_ago)


def test_purge_clears_old_finished_scripts_and_keeps_the_record(staff_client, agent, job) -> None:
    from audit.models import AuditLog

    old = _finished_task(staff_client, agent, job, days_ago=31)
    recent = _finished_task(staff_client, agent, job, days_ago=2)
    sha, signature = old.zpl_sha256, old.signature
    result = services.purge_old_print_data(script_days=30)
    assert result["scripts_cleared"] == 1
    old.refresh_from_db()
    recent.refresh_from_db()
    assert old.zpl == "" and old.zpl_sha256 == sha and old.signature == signature
    assert old.status == PrintTask.PRINTED and old.finished_at is not None
    assert recent.zpl.startswith("^XA")
    log = AuditLog.objects.get(action="label_print_scripts_cleared")
    assert log.new_values == {"task_ids": [old.pk], "older_than_days": 30}
    # Running again changes nothing.
    assert services.purge_old_print_data(script_days=30)["scripts_cleared"] == 0


def test_purge_never_touches_waiting_or_sent_orders(staff_client, agent, job) -> None:
    assert queue(staff_client, job).status_code == 201
    waiting = PrintTask.objects.get()
    PrintTask.objects.filter(pk=waiting.pk).update(created_at=timezone.now() - timedelta(days=90))
    agent.call("GET", "/api/v1/labelprint/agent/tasks/")  # now sent, never finished
    assert services.purge_old_print_data(script_days=1)["scripts_cleared"] == 0
    assert PrintTask.objects.get(pk=waiting.pk).zpl.startswith("^XA")


def test_purge_deletes_nonces_older_than_an_hour_for_every_agent(agent) -> None:
    from labelprint.security import NONCE_KEEP

    silent = PrintAgent.objects.create(name="Revoked PC", status=PrintAgent.STATUS_REVOKED)
    old = AgentNonce.objects.create(agent=silent, nonce="old-nonce-0000000001")
    fresh = AgentNonce.objects.create(agent=silent, nonce="fresh-nonce-00000001")
    AgentNonce.objects.filter(pk=old.pk).update(
        created_at=timezone.now() - NONCE_KEEP - timedelta(minutes=1)
    )
    assert services.purge_old_print_data()["nonces_deleted"] >= 1
    assert not AgentNonce.objects.filter(pk=old.pk).exists()
    assert AgentNonce.objects.filter(pk=fresh.pk).exists()


def test_a_script_can_only_be_cleared_and_only_once_finished(staff_client, agent, job) -> None:
    assert queue(staff_client, job).status_code == 201
    task = PrintTask.objects.get()
    task.zpl = ""
    with pytest.raises(PermissionError):
        task.save()  # still waiting: an agent could still take it
    task = PrintTask.objects.get()
    task.zpl = task.zpl.replace("^XZ", "^FO1,1^FDX^FS^XZ")
    with pytest.raises(PermissionError):
        task.save(update_fields=["zpl"])  # changed, not cleared
    task = _finish_waiting(agent, days_ago=0)
    task.zpl = "^XA^XZ"
    with pytest.raises(PermissionError):
        task.save()  # finished, but a different script is still refused
    task.zpl = ""
    task.save(update_fields=["zpl"])
    task.status = PrintTask.FAILED
    task.save(update_fields=["status"])  # later saves of a cleared order still work


def test_purge_refuses_less_than_a_day_and_the_command_reports(staff_client, agent, job) -> None:
    from io import StringIO

    from django.core.management import CommandError, call_command

    with pytest.raises(services.PrintQueueError):
        services.purge_old_print_data(script_days=0)
    with pytest.raises(CommandError):
        call_command("purge_label_print_data", "--days", "0")
    _finished_task(staff_client, agent, job, days_ago=40)
    out = StringIO()
    call_command("purge_label_print_data", "--days", "30", stdout=out)
    assert "cleared 1 print scripts" in out.getvalue()


def test_purge_is_scheduled_daily_and_registered(settings) -> None:
    from celery.schedules import crontab

    from config.celery import app

    entries = {e["task"]: e["schedule"] for e in settings.CELERY_BEAT_SCHEDULE.values()}
    assert isinstance(entries["labelprint.tasks.purge_label_print_data_task"], crontab)
    app.loader.import_default_modules()
    assert "labelprint.tasks.purge_label_print_data_task" in app.tasks


def test_orders_show_their_job_template_label_count_and_error(staff_client, agent, job) -> None:
    made = queue(staff_client, job)
    assert made.status_code == 201
    body = made.json()
    assert (body["job_number"], body["template"], body["labels"]) == (
        job.job_number,
        "mrp-50x30",
        2,
    )
    tid = agent.call("GET", "/api/v1/labelprint/agent/tasks/").json()[0]["task_id"]
    agent.call(
        "POST",
        f"/api/v1/labelprint/agent/tasks/{tid}/result/",
        {"outcome": "failed", "error": "Printer out of labels"},
    )
    listed = staff_client.get("/api/v1/labelprint/tasks/").json()[0]
    assert listed["job_number"] == job.job_number
    assert listed["template"] == "mrp-50x30" and listed["labels"] == 2
    assert listed["status"] == "failed" and listed["error"] == "Printer out of labels"


# ------------------------------------------------------------------ monitoring
def _metrics(client, settings) -> dict[str, float]:
    settings.METRICS_TOKEN = "label-metrics-token"
    body = client.get("/metrics", HTTP_AUTHORIZATION="Bearer label-metrics-token").content.decode()
    return {
        name: float(value) for name, value in re.findall(r"^(avn_label_\w+) (\S+)$", body, re.M)
    }


def test_metrics_show_waiting_stuck_failed_orders_and_silent_agents(
    staff_client, agent, job, settings, monkeypatch
) -> None:
    from common import metrics as common_metrics

    monkeypatch.setattr(common_metrics, "broker_queue_depths", lambda: None)
    client = APIClient()
    assert _metrics(client, settings) == {
        "avn_label_agents_silent": 0.0,
        "avn_label_print_tasks_waiting": 0.0,
        "avn_label_print_tasks_stuck": 0.0,
        "avn_label_print_tasks_failed_total": 0.0,
        "avn_label_signing_problem": 0.0,
    }

    tid = queue(staff_client, job).json()["id"]
    assert _metrics(client, settings)["avn_label_print_tasks_waiting"] == 0  # only just made
    PrintTask.objects.filter(pk=tid).update(created_at=timezone.now() - services.WAITING_AFTER * 2)
    assert _metrics(client, settings)["avn_label_print_tasks_waiting"] == 1

    agent.call("GET", "/api/v1/labelprint/agent/tasks/")  # the agent takes it
    PrintTask.objects.filter(pk=tid).update(sent_at=timezone.now() - services.STUCK_AFTER * 2)
    seen = _metrics(client, settings)
    assert (seen["avn_label_print_tasks_waiting"], seen["avn_label_print_tasks_stuck"]) == (0, 1)

    agent.call(
        "POST", f"/api/v1/labelprint/agent/tasks/{tid}/result/", {"outcome": "failed", "error": "x"}
    )
    PrintAgent.objects.update(last_seen_at=timezone.now() - services.SILENT_AFTER * 2)
    seen = _metrics(client, settings)
    assert seen["avn_label_print_tasks_stuck"] == 0
    assert seen["avn_label_print_tasks_failed_total"] == 1
    assert seen["avn_label_agents_silent"] == 1


def test_signing_problem_metric_follows_the_flag_and_the_key(settings, monkeypatch) -> None:
    from common import metrics as common_metrics

    monkeypatch.setattr(common_metrics, "broker_queue_depths", lambda: None)
    client = APIClient()
    settings.LABEL_JOB_SIGNING_KEY = ""
    assert _metrics(client, settings)["avn_label_signing_problem"] == 1
    set_flag("label_management", False)
    cache.clear()
    assert _metrics(client, settings)["avn_label_signing_problem"] == 0
