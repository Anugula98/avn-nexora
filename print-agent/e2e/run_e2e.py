"""End to end: the compiled Go agent against the real Django server over HTTP.

Needs PostgreSQL (set PGHOST/PGUSER/PGPASSWORD as for psql), Go, and the backend's Python
environment. It creates and drops a throwaway database, so it never touches real data:

    cd print-agent && PGHOST=localhost PGUSER=postgres PGPASSWORD=postgres \
        python e2e/run_e2e.py

What it proves (each step asserts): enrolment with a one-time code, a signed order printed once
(dry-run file, not a real printer), a replayed enrolment code refused, an order tampered with in
the database refused by the agent and reported failed, and a revoked agent cut off.
"""

from __future__ import annotations

import glob
import os
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BACKEND, AGENT = ROOT / "backend", ROOT / "print-agent"
DB = "avn_nexora_e2e_agent"
PORT = "8765"
HOST = os.environ.get("PGHOST", "localhost")
USER, PASSWORD = os.environ.get("PGUSER", "postgres"), os.environ.get("PGPASSWORD", "postgres")


def say(msg: str) -> None:
    print(f"\n== {msg}", flush=True)


def check(condition: bool, message: str) -> None:
    print(("  ok   " if condition else "  FAIL ") + message, flush=True)
    if not condition:
        raise SystemExit(1)


def psql(sql: str) -> None:
    env = {**os.environ, "PGPASSWORD": PASSWORD}
    subprocess.run(["psql", "-h", HOST, "-U", USER, "-d", "postgres", "-c", sql],
                   check=True, env=env, capture_output=True)


def main() -> None:
    sys.path.insert(0, str(BACKEND))
    work = Path(tempfile.mkdtemp(prefix="agent-e2e-"))
    exe = work / "printagent"
    say("build the agent")
    subprocess.run(["go", "build", "-o", str(exe), "./cmd/printagent"], cwd=AGENT, check=True)

    say("throwaway database and server")
    psql(f"DROP DATABASE IF EXISTS {DB}")
    psql(f"CREATE DATABASE {DB}")
    import base64
    signing_key = base64.b64encode(os.urandom(32)).decode()
    env = {
        **os.environ, "DJANGO_SETTINGS_MODULE": "e2e_settings", "E2E_DB": DB,
        "PYTHONPATH": os.pathsep.join([str(BACKEND), str(Path(__file__).parent)]),
        "PGHOST": HOST, "PGUSER": USER, "PGPASSWORD": PASSWORD,
        "LABEL_JOB_SIGNING_KEY": signing_key,
    }
    os.environ.update(env)
    sys.path.insert(0, str(Path(__file__).parent))
    subprocess.run([sys.executable, "manage.py", "migrate", "-v", "0"], cwd=BACKEND, env=env, check=True)
    server = None
    try:
        import django
        django.setup()
        from decimal import Decimal

        from catalog.models import Brand, Category, Product, ProductVariant
        from common.flags import set_flag
        from labelprint import services as q
        from labelprint.models import PrintTask
        from labels import services as labels
        from labels.starters import ensure_starter_templates

        set_flag("label_management", True)
        ensure_starter_templates()
        product = Product.objects.create(
            name="PLA", slug="pla", product_type="filament",
            brand=Brand.objects.create(name="AVN", slug="avn"),
            category=Category.objects.create(name="F", slug="f"))
        variant = ProductVariant.objects.create(
            product=product, sku="PLA-1", title="Black", price_inr=Decimal("899"), mrp_inr=Decimal("999"))
        labels.assign_barcode(variant_id=variant.pk)

        def new_job(copies: int):
            job, _ = labels.create_job(
                template_code="mrp-50x30", items=[{"variant_id": variant.pk, "copies": copies}])
            return job

        # Data first, then the server: its in-memory cache must never see the flag switched off.
        server = subprocess.Popen(
            [sys.executable, "manage.py", "runserver", f"127.0.0.1:{PORT}", "--noreload"],
            cwd=BACKEND, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        url = f"http://127.0.0.1:{PORT}"
        for _ in range(60):
            try:
                urllib.request.urlopen(url + "/api/v1/labelprint/agent/tasks/", timeout=1)
            except urllib.error.HTTPError:
                break  # any HTTP answer means the server is up
            except OSError:
                time.sleep(0.5)
        agent_dir, out_dir = work / "agent", work / "printed"

        def agent(*args: str, expect: int = 0) -> subprocess.CompletedProcess:
            done = subprocess.run([str(exe), *args], capture_output=True, text=True)
            if expect is not None and done.returncode != expect:
                print(done.stdout, done.stderr)
            return done

        say("enrolment")
        record, code = q.create_agent(name="Counter PC")
        printer = q.create_printer(code="zebra-1", name="Zebra", windows_queue="ZDesigner ZD220",
                                   dpi=203, media_width_mm=Decimal("100"), agent=record)
        res = agent("enrol", "-server", url, "-code", code, "-dir", str(agent_dir),
                    "-printer", 'zebra-1=ZDesigner ZD220@203', "-allow-unprotected-key")
        check(res.returncode == 0 and "Enrolled" in res.stdout, "agent enrols with the one-time code")
        again = agent("enrol", "-server", url, "-code", code, "-dir", str(work / "second"),
                      "-printer", "zebra-1=ZDesigner ZD220@203", "-allow-unprotected-key", expect=1)
        check(again.returncode == 1 and "not valid" in again.stderr, "the same code cannot enrol twice")
        record.refresh_from_db()
        check(record.status == "active" and record.enrolment_code_hash == "", "server marks the agent active")

        say("selftest")
        st = agent("selftest", "-dir", str(agent_dir), "-dry-run-dir", str(out_dir), expect=0)
        check(st.returncode == 0 and "All checks passed" in st.stdout and "signed in as" in st.stdout,
              "selftest passes against the real server and prints nothing")
        check(not glob.glob(str(out_dir / "*.zpl")), "selftest printed nothing")

        say("a signed order is printed once")
        task = q.queue_task(label_job_id=new_job(2).pk, printer=printer)
        run = ["run", "-once", "-dir", str(agent_dir), "-dry-run-dir", str(out_dir)]
        check(agent(*run).returncode == 0, "agent poll round succeeds")
        files = sorted(glob.glob(str(out_dir / "*.zpl")))
        script = Path(files[0]).read_text() if files else ""
        check(len(files) == 1 and script.startswith("^XA") and "^PQ2,0,1,N" in script,
              "exactly one ZPL file with 2 copies was produced")
        task.refresh_from_db()
        check(task.status == "printed", "server shows the order as printed")
        agent(*run)
        check(len(glob.glob(str(out_dir / "*.zpl"))) == 1, "polling again prints nothing more")

        say("an order altered in the database is refused by the agent")
        evil = q.queue_task(label_job_id=new_job(1).pk, printer=printer)
        PrintTask.objects.filter(pk=evil.pk).update(zpl=evil.zpl.replace("^XZ", "~JR^XZ"))
        agent(*run)
        evil.refresh_from_db()
        check(evil.status == "failed" and "Refused by agent" in evil.error,
              f"agent refused and reported it ({evil.error[:60]!r})")
        check(len(glob.glob(str(out_dir / "*.zpl"))) == 1, "nothing was printed for the altered order")

        say("a revoked agent is cut off")
        pending = q.queue_task(label_job_id=new_job(1).pk, printer=printer)
        q.revoke_agent(agent=record)
        done = agent(*run, expect=None)
        check(done.returncode != 0 or "refused" in done.stderr.lower(), "revoked agent is refused")
        st = agent("selftest", "-dir", str(agent_dir), "-dry-run-dir", str(out_dir), expect=None)
        check(st.returncode == 1 and "revoked" in st.stdout, "selftest explains that the agent was revoked")
        pending.refresh_from_db()
        check(pending.status == "cancelled", "its waiting order was cancelled")
        check(len(glob.glob(str(out_dir / "*.zpl"))) == 1, "nothing more was printed")
        print("\nALL END-TO-END CHECKS PASSED")
    finally:
        if server is not None:
            server.terminate()
            server.wait(timeout=10)
        shutil.rmtree(work, ignore_errors=True)
        psql(f"DROP DATABASE IF EXISTS {DB} WITH (FORCE)")


if __name__ == "__main__":
    main()
