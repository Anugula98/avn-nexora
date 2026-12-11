"""Local fault drills: database down, payment failure, stuck queue.

    python scripts/ops/fault_drill.py --db avn_nexora_e2e --redis redis://localhost:6380/7

Each drill checks that the failure is *detected and reported*, not just survived:
  database down  - point Django at a closed port: /healthz stays 200 (process alive) and
                   /readyz answers 503 naming the database.
  payment failure - /metrics reports failed payments recorded in --db (run the e2e journeys,
                   which include a failed payment and a retry, to populate it).
  stuck queue    - with no worker, queue tasks on a real Redis broker: /metrics shows the depth.
                   Then point at a broker that is down: /metrics answers quickly with
                   avn_celery_broker_up 0.

This is a rehearsal on one machine. It does not replace a staging drill with alerting.
Connection settings come from POSTGRES_* (password never printed). Writes a JSON report.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import socket
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BACKEND = ROOT / "backend"
TOKEN = "drill-metrics-token"  # noqa: S105 (local drill only)

PROBE = r"""
import json, time
from django.test import Client
c = Client(raise_request_exception=False)  # record what a server would answer
out = {}
t = time.monotonic()
for path in ("/healthz", "/readyz"):
    t0 = time.monotonic()
    r = c.get(path)
    out[path] = {"status": r.status_code, "body": r.json(), "seconds": round(time.monotonic() - t0, 1)}
m = c.get("/metrics", HTTP_AUTHORIZATION="Bearer TOKEN")
out["/metrics"] = {"status": m.status_code, "body": m.content.decode()}
out["seconds"] = round(time.monotonic() - t, 2)
print("PROBE_JSON=" + json.dumps(out))
""".replace("TOKEN", TOKEN)

ENQUEUE = r"""
from config.celery import app
for i in range(N):
    app.send_task("invoices.tasks.issue_invoice_for_order_task", args=[0], queue="celery")
print("queued", N)
"""


def closed_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def django(code: str, env_extra: dict[str, str]) -> dict:
    env = {**os.environ, "DJANGO_SETTINGS_MODULE": "config.settings.ci", "METRICS_TOKEN": TOKEN,
           "DJANGO_ALLOWED_HOSTS": "testserver", **env_extra}
    out = subprocess.run([sys.executable, "manage.py", "shell", "-c", code], cwd=BACKEND, env=env,
                         capture_output=True, text=True, timeout=120)
    line = next((ln for ln in out.stdout.splitlines() if ln.startswith("PROBE_JSON=")), None)
    if line is None:
        return {"error": (out.stdout + out.stderr)[-1500:]}
    return json.loads(line.split("=", 1)[1])


def metric(body: str, name: str) -> str | None:
    for ln in body.splitlines():
        if ln.startswith(name + " ") or ln.startswith(name + "{"):
            return ln
    return None


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--db", required=True, help="database holding e2e data (failed payments)")
    ap.add_argument("--redis", required=True, help="a Redis 6.2+ URL to use as the broker")
    ap.add_argument("--report", default=str(ROOT / "backups" / "fault_drill_report.json"))
    args = ap.parse_args()
    report: dict = {"started": dt.datetime.now(dt.UTC).isoformat(), "drills": {}}
    base = {"POSTGRES_DB": args.db, "REDIS_URL": args.redis, "CELERY_BROKER_URL": args.redis,
            "CELERY_RESULT_BACKEND": args.redis}

    # 1. Database down.
    probe = django(PROBE, {**base, "POSTGRES_PORT": str(closed_port())})
    ok = (probe.get("/healthz", {}).get("status") == 200
          and probe.get("/readyz", {}).get("status") == 503
          and "error" in probe.get("/readyz", {}).get("body", {}).get("checks", {}).get("database", ""))
    report["drills"]["database_down"] = {
        "pass": ok, "healthz": probe.get("/healthz"), "readyz": probe.get("/readyz"),
        "metrics_status": probe.get("/metrics", {}).get("status"), "error": probe.get("error"),
    }

    # 2. Payment failure visible in metrics.
    probe = django(PROBE, base)
    body = probe.get("/metrics", {}).get("body", "")
    line = metric(body, "avn_payment_failed_attempts_total")
    failures = int(line.split()[-1]) if line else -1
    report["drills"]["payment_failure"] = {
        "pass": failures >= 1, "metric": line,
        "still_failed_payments": metric(body, "avn_payment_failures_total"), "error": probe.get("error"),
    }

    # 3. Stuck queue: tasks pile up with no worker, and the depth is reported.
    subprocess.run([sys.executable, "-c", "import redis,sys;redis.Redis.from_url(sys.argv[1]).delete('celery')",
                    args.redis], check=True)
    env = {**os.environ, "DJANGO_SETTINGS_MODULE": "config.settings.ci", **base, "CELERY_TASK_ALWAYS_EAGER": "0"}
    # ci settings run tasks eagerly; publish through the broker explicitly instead.
    enqueue = ENQUEUE.replace("N", "5").replace("from config.celery import app",
                                                "from config.celery import app\napp.conf.task_always_eager = False")
    subprocess.run([sys.executable, "manage.py", "shell", "-c", enqueue], cwd=BACKEND, env=env, check=True,
                   capture_output=True, timeout=120)
    probe = django(PROBE, base)
    body = probe.get("/metrics", {}).get("body", "")
    depth = metric(body, "avn_celery_queue_depth")
    up = metric(body, "avn_celery_broker_up")
    stuck_ok = depth == 'avn_celery_queue_depth{queue="celery"} 5' and up == "avn_celery_broker_up 1"
    subprocess.run([sys.executable, "-c", "import redis,sys;redis.Redis.from_url(sys.argv[1]).delete('celery')",
                    args.redis], check=True)

    dead = f"redis://127.0.0.1:{closed_port()}/0"
    probe_down = django(PROBE, {**base, "CELERY_BROKER_URL": dead})
    down_body = probe_down.get("/metrics", {}).get("body", "")
    down_ok = (probe_down.get("/metrics", {}).get("status") == 200
               and metric(down_body, "avn_celery_broker_up") == "avn_celery_broker_up 0"
               and probe_down.get("seconds", 99) < 15)
    report["drills"]["stuck_queue"] = {
        "pass": stuck_ok and down_ok,
        "with_5_tasks_and_no_worker": {"depth": depth, "broker_up": up},
        "broker_down": {"broker_up": metric(down_body, "avn_celery_broker_up"),
                        "metrics_status": probe_down.get("/metrics", {}).get("status"),
                        "probe_seconds": probe_down.get("seconds")},
    }

    report["result"] = "PASS" if all(d["pass"] for d in report["drills"].values()) else "FAIL"
    report["finished"] = dt.datetime.now(dt.UTC).isoformat()
    Path(args.report).parent.mkdir(parents=True, exist_ok=True)
    Path(args.report).write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))
    sys.exit(0 if report["result"] == "PASS" else 1)


if __name__ == "__main__":
    main()
