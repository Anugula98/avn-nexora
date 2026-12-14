"""Deploy a version with a harmless new migration, take an order on it, and roll back.

    python scripts/ops/drill_stack.py up --dir <dir> --dump <demo backup> [--build]
    python scripts/ops/rollback_rehearsal.py --dir <dir> --report report.json

Follows "Rollback procedure" in docs/DEPLOYMENT.md on the drill stack. The next version is a copy of
backend/ with one nullable column and its migration. Both ways back are tried: code only (the old
code on the new database), then the migration as well. It replaces processes on one computer: it
does not cover container images, the shop's build or the host's traffic switch.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import shutil
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path

from drill_stack import API_PORT, DB, PG_PORT, ROOT, Stack, get, wait_port

MIGRATION = '''from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("common", "{previous}")]
    operations = [
        migrations.AddField(
            "featureflag", "drill_note", models.CharField(max_length=20, null=True, blank=True)
        )
    ]
'''
STATE = """
import json
from orders.models import Order
from invoices.models import Invoice
from django.db import connection
cols = [c.name for c in connection.introspection.get_table_description(connection.cursor(), "common_featureflag")]
print("STATE=" + json.dumps({"orders": Order.objects.count(), "invoices": Invoice.objects.count(), "new_column": "drill_note" in cols}))
"""
ORDER = """
from orders.models import Order
n = Order.objects.create(customer_email="rollback@demo.avnnexora.invalid", subtotal_inr=100, total_inr=100)
print("STATE=" + __import__("json").dumps(n.order_number))
"""


def manage(stack: Stack, *args: str) -> str:
    done = subprocess.run([sys.executable, "manage.py", *args], cwd=stack.backend, env=stack.env(),
                          capture_output=True, text=True, stdin=subprocess.DEVNULL)
    if done.returncode:
        sys.exit(f"manage.py {args[0]} failed:\n{done.stdout[-800:]}{done.stderr[-1500:]}")
    return done.stdout


def state(stack: Stack, code: str = STATE):
    line = next(ln for ln in manage(stack, "shell", "-c", code).splitlines() if ln.startswith("STATE="))
    return json.loads(line[6:])


def smoke() -> dict[str, int]:
    return {p: get(p)["status"] for p in ("/healthz", "/readyz", "/api/v1/catalog/products/")}


class Downtime(threading.Thread):
    """Asks /healthz five times a second and adds up the time without an answer."""

    def __init__(self) -> None:
        super().__init__(daemon=True)
        self.seconds, self.running = 0.0, True

    def run(self) -> None:
        while self.running:
            began = time.monotonic()
            try:
                urllib.request.urlopen(f"http://127.0.0.1:{API_PORT}/healthz", timeout=2).close()  # noqa: S310
                ok = True
            except (urllib.error.URLError, OSError):
                ok = False
            time.sleep(0.2)
            if not ok:
                self.seconds += time.monotonic() - began


def switch(stack: Stack, backend: Path) -> float:
    watch = Downtime()
    watch.start()
    for part in ("worker", "api"):
        stack.stop(part)
    stack.backend = backend
    for part in ("api", "worker"):
        stack.start(part)
    wait_port(API_PORT)
    time.sleep(1)
    watch.running = False
    watch.join()
    return round(watch.seconds, 1)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dir", required=True)
    ap.add_argument("--report", required=True)
    args = ap.parse_args()
    stack = Stack(Path(args.dir))
    current = stack.backend
    following = stack.dir / "next" / "backend"
    shutil.rmtree(following, ignore_errors=True)
    shutil.copytree(current, following, ignore=shutil.ignore_patterns(
        ".venv", "__pycache__", "media", "private_storage", "staticfiles", ".mypy_cache", ".pytest_cache"))
    migrations = following / "common" / "migrations"
    previous = sorted(p.stem for p in migrations.glob("0*.py"))[-1]
    (migrations / "9999_drill_note.py").write_text(MIGRATION.format(previous=previous))
    models = following / "common" / "models.py"
    text = models.read_text(encoding="utf-8")
    marker = "    enabled = models.BooleanField(default=False)\n"
    models.write_text(text.replace(
        marker, marker + "    drill_note = models.CharField(max_length=20, null=True, blank=True)\n", 1), encoding="utf-8")

    steps: list[dict] = []

    def step(name: str, act) -> None:
        began = time.monotonic()
        result = act()
        steps.append({"step": name, "seconds": round(time.monotonic() - began, 1), "result": result})
        print(json.dumps(steps[-1]), flush=True)

    def backup() -> int:
        target = stack.dir / "before_deploy.dump"
        subprocess.run([stack.tool("pg_dump", "PG_BIN"), "-h", "127.0.0.1", "-p", str(PG_PORT), "-U",
                        "postgres", "-Fc", "-d", DB, "-f", str(target)], check=True)
        return target.stat().st_size

    def on(backend: Path, *command: str) -> str:
        kept, stack.backend = stack.backend, backend
        try:
            return (manage(stack, *command).strip().splitlines() or ["ok"])[-1].strip()
        finally:
            stack.backend = kept

    began = dt.datetime.now(dt.UTC).isoformat()
    before = state(stack)
    step("backup before the deploy (bytes)", backup)
    step("migrate with the new version", lambda: on(following, "migrate", "--noinput"))
    step("switch to the new version (seconds without an answer)", lambda: switch(stack, following))
    step("smoke check, new version", smoke)
    step("an order arrives on the new version", lambda: state(stack, ORDER))
    deployed = state(stack)
    rollback = time.monotonic()
    step("roll back the code only (seconds without an answer)", lambda: switch(stack, current))
    step("smoke check, old code on the new database", smoke)
    step("reverse the migration with the new version's files",
         lambda: on(following, "migrate", "common", previous))
    step("migrate --check, old version", lambda: on(current, "migrate", "--check"))
    step("smoke check, old version", smoke)
    total = round(time.monotonic() - rollback, 1)
    after = state(stack)
    ok = (
        all(set(s["result"].values()) == {200} for s in steps if s["step"].startswith("smoke"))
        and deployed["new_column"] and not after["new_column"]
        and after["orders"] == before["orders"] + 1 and after["invoices"] == before["invoices"]
    )
    report = {"started": began, "result": "PASS" if ok else "FAIL", "steps": steps,
              "rollback_seconds_in_total": total, "before": before, "deployed": deployed, "after": after}
    Path(args.report).write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(report["result"], total, before, after)
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
