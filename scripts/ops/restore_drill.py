"""Backup-and-restore drill: prove a backup can be restored into a clean database and used.

    python scripts/ops/restore_drill.py --source avn_nexora --target avn_nexora_restore_drill

Steps, each of which must pass:
  1. pg_dump the source database (custom format) to a file.
  2. Create the target database from scratch (it must not already exist, unless --replace)
     and pg_restore the dump into it.
  3. Compare exact row counts for every table in the public schema.
  4. Against the restored database: `migrate --check` (nothing unapplied) and `check`.
  5. With --files: pack the private files (object storage) as well, restore them into an empty
     folder and compare every checksum.
  6. Smoke checks through Django's test client: /healthz, /readyz, the product list, and every
     order and invoice row can be read through the ORM. With --login-email (and the password in
     DRILL_LOGIN_PASSWORD): sign in, open a past order and download its invoice. The stored
     invoice paths are first pointed at a folder that does not exist, as on a new server, so the
     file can only come from the restored copy.

The report holds how long each step took, the age of the backup when service was back (worst
data loss if the server had died right after the dump started) and the total recovery time.

Connection settings come from POSTGRES_HOST/PORT/USER/PASSWORD (the password is never
printed). pg_dump/pg_restore/psql are taken from PATH, or from PG_BIN.
Writes a JSON report (--report) with the date, versions, counts and results.
"""

from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tarfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BACKEND = ROOT / "backend"


def tool(name: str) -> str:
    pg_bin = os.environ.get("PG_BIN")
    found = shutil.which(name, path=pg_bin) if pg_bin else shutil.which(name)
    if not found:
        sys.exit(f"{name} not found (add PostgreSQL's bin directory to PATH or set PG_BIN)")
    return found


def pg_env() -> dict[str, str]:
    env = dict(os.environ)
    env["PGHOST"] = os.environ.get("POSTGRES_HOST", "localhost")
    env["PGPORT"] = os.environ.get("POSTGRES_PORT", "5432")
    env["PGUSER"] = os.environ.get("POSTGRES_USER", "postgres")
    env["PGPASSWORD"] = os.environ.get("POSTGRES_PASSWORD", "")
    return env


def psql(sql: str, db: str = "postgres") -> str:
    out = subprocess.run(
        [tool("psql"), "-X", "-q", "-At", "-d", db, "-c", sql],
        env=pg_env(), check=True, capture_output=True, text=True,
    )
    return out.stdout.strip()


def row_counts(db: str) -> dict[str, int]:
    tables = psql(
        "SELECT tablename FROM pg_tables WHERE schemaname = 'public' ORDER BY tablename", db
    ).splitlines()
    if not tables:
        return {}
    union = " UNION ALL ".join(f"SELECT '{t}', count(*) FROM public.\"{t}\"" for t in tables)
    counts = {}
    for line in psql(union, db).splitlines():
        name, n = line.split("|")
        counts[name] = int(n)
    return counts


def django(args: list[str], db: str, *, extra_env: dict[str, str] | None = None) -> subprocess.CompletedProcess:
    env = {**pg_env(), "POSTGRES_DB": db, "DJANGO_SETTINGS_MODULE": "drill_settings",
           "PYTHONPATH": str(Path(__file__).parent), **(extra_env or {})}
    return subprocess.run([sys.executable, "manage.py", *args], cwd=BACKEND, env=env,
                          capture_output=True, text=True)


def checksums(root: Path) -> dict[str, str]:
    return {p.relative_to(root).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted(root.rglob("*")) if p.is_file()}


SMOKE = r"""
import json, os
from django.test import Client
from django.db.models import Sum
from orders.models import Order
from invoices.models import Invoice
from payments.models import Payment
from catalog.models import Product
from accounts.models import User

out = {}
c = Client()
out["healthz"] = c.get("/healthz").status_code
ready = c.get("/readyz")
out["readyz"] = ready.status_code
out["readyz_body"] = ready.json()
from django.test import override_settings
with override_settings(SHOW_DEMO_PRODUCTS=True):  # demo/e2e data is DEMO-only; production has none
    products = c.get("/api/v1/catalog/products/")
out["products_status"] = products.status_code
out["products_listed"] = products.json().get("count")
out["orders_readable"] = sum(1 for _ in Order.objects.iterator())
out["invoices_readable"] = sum(1 for _ in Invoice.objects.iterator())
out["payments_captured_total"] = str(Payment.objects.filter(status="captured").aggregate(s=Sum("amount_inr"))["s"] or 0)
out["users"] = User.objects.count()
out["active_products"] = Product.objects.filter(is_active=True).count()
email, password = os.environ.get("DRILL_LOGIN_EMAIL"), os.environ.get("DRILL_LOGIN_PASSWORD")
if email:
    c.get("/api/v1/auth/csrf/")
    r = Client(enforce_csrf_checks=False).post(
        "/api/v1/auth/login/", {"email": email, "password": password, "totp_code": ""},
        content_type="application/json")
    out["login_status"] = r.status_code
    c.post("/api/v1/auth/login/", {"email": email, "password": password, "totp_code": ""},
           content_type="application/json")
    mine = c.get("/api/v1/invoices/").json()
    from django.conf import settings
    from pathlib import Path
    out["past_order_status"] = out["invoice_status"] = None
    out["invoice_same_as_restored_file"] = False
    if mine:
        inv = Invoice.objects.select_related("order").get(pk=mine[0]["id"])
        order = c.get(f"/api/v1/orders/{inv.order.order_number}/")
        out["past_order_status"] = order.status_code
        link = c.get(f"/api/v1/invoices/{inv.pk}/download-link/").json()["download_url"]
        pdf = c.get(link)
        out["invoice_status"] = pdf.status_code
        body = b"".join(pdf.streaming_content) if pdf.streaming else pdf.content
        name = inv.invoice_number.replace("/", "_") + ".pdf"
        kept = Path(settings.PRIVATE_STORAGE_ROOT) / "invoices" / name
        out["invoice_bytes"] = len(body)
        out["invoice_same_as_restored_file"] = kept.is_file() and kept.read_bytes() == body
        out["other_customer_order_status"] = Client().get(
            f"/api/v1/orders/{inv.order.order_number}/").status_code
print("SMOKE_JSON=" + json.dumps(out))
"""


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--source", required=True)
    ap.add_argument("--target", required=True)
    ap.add_argument("--dump", default=str(ROOT / "backups" / "restore_drill.dump"))
    ap.add_argument("--report", default=str(ROOT / "backups" / "restore_drill_report.json"))
    ap.add_argument("--replace", action="store_true", help="drop the target database first if it exists")
    ap.add_argument("--login-email")
    ap.add_argument("--files", help="folder with the private files (PRIVATE_STORAGE_ROOT) to back up too")
    args = ap.parse_args()
    password = os.environ.get("DRILL_LOGIN_PASSWORD", "")
    if args.login_email and not password:
        sys.exit("set DRILL_LOGIN_PASSWORD (it is not an argument, so it stays out of process lists)")
    steps: dict[str, float] = {}

    def timed(name: str, since: float) -> float:
        now = time.monotonic()
        steps[name] = round(now - since, 1)
        return now
    if args.source == args.target:
        sys.exit("source and target must differ")

    report: dict = {"started": dt.datetime.now(dt.UTC).isoformat(), "source": args.source, "target": args.target}
    report["server_version"] = psql("SHOW server_version")
    report["pg_dump_version"] = subprocess.run([tool("pg_dump"), "--version"], capture_output=True, text=True).stdout.strip()

    dump = Path(args.dump)
    dump.parent.mkdir(parents=True, exist_ok=True)
    print(f"1. pg_dump {args.source} -> {dump}")
    t = began = time.monotonic()
    subprocess.run([tool("pg_dump"), "-Fc", "--no-owner", "--no-privileges", "-d", args.source, "-f", str(dump)],
                   env=pg_env(), check=True)
    report["dump_bytes"] = dump.stat().st_size
    files = Path(args.files) if args.files else None
    archive = dump.with_suffix(".files.tar.gz")
    if files:
        with tarfile.open(archive, "w:gz") as tar:
            tar.add(files, arcname=".")
        report["files_archive_bytes"] = archive.stat().st_size
    t = recovery = timed("backup", t)

    exists = psql(f"SELECT 1 FROM pg_database WHERE datname = '{args.target}'")
    if exists:
        if not args.replace:
            sys.exit(f"target database {args.target} already exists (pass --replace to drop it)")
        psql(f'DROP DATABASE "{args.target}" WITH (FORCE)')
    print(f"2. create {args.target} and pg_restore")
    psql(f'CREATE DATABASE "{args.target}"')
    subprocess.run([tool("pg_restore"), "--no-owner", "--no-privileges", "--exit-on-error", "-d", args.target, str(dump)],
                   env=pg_env(), check=True)

    t = timed("restore_database", t)
    restored_files = dump.parent / f"{args.target}_files"
    shutil.rmtree(restored_files, ignore_errors=True)
    restored_files.mkdir(parents=True)
    file_mismatches: list[str] = []
    if files:
        with tarfile.open(archive) as tar:
            tar.extractall(restored_files, filter="data")
        before, after = checksums(files), checksums(restored_files)
        file_mismatches = sorted(k for k in {*before, *after} if before.get(k) != after.get(k))
        report["files"] = len(before)
        report["file_mismatches"] = file_mismatches
        # A new server has other folders: the old absolute paths must not be needed.
        psql("UPDATE invoices_invoice SET pdf_path = '/old-server/invoices/' || "
             "regexp_replace(pdf_path, '^.*[/\\\\]', '')", args.target)
        t = timed("restore_files", t)

    print("3. compare row counts")
    src, dst = row_counts(args.source), row_counts(args.target)
    mismatches = {t: (src.get(t), dst.get(t)) for t in sorted(set(src) | set(dst)) if src.get(t) != dst.get(t)}
    report["tables"] = len(src)
    report["rows"] = sum(src.values())
    report["count_mismatches"] = mismatches
    key = ["accounts_user", "catalog_product", "orders_order", "payments_payment", "invoices_invoice",
           "invoices_creditnote", "returns_returnrequest", "manufacturing_printjob", "b2b_organisation"]
    report["key_table_rows"] = {t: dst.get(t) for t in key if t in dst}

    print("4. migrate --check and check against the restored database")
    mig = django(["migrate", "--check"], args.target)
    chk = django(["check"], args.target)
    report["migrate_check"] = "pass" if mig.returncode == 0 else f"fail: {mig.stdout[-400:]}{mig.stderr[-400:]}"
    report["django_check"] = "pass" if chk.returncode == 0 else f"fail: {chk.stderr[-400:]}"

    print("6. smoke checks")
    t = timed("verify", t)
    extra = {"DRILL_PRIVATE_ROOT": str(restored_files)}
    if args.login_email:
        extra |= {"DRILL_LOGIN_EMAIL": args.login_email, "DRILL_LOGIN_PASSWORD": password}
    smoke = django(["shell", "-c", SMOKE], args.target, extra_env=extra)
    line = next((ln for ln in smoke.stdout.splitlines() if ln.startswith("SMOKE_JSON=")), None)
    report["smoke"] = json.loads(line.split("=", 1)[1]) if line else {"error": smoke.stderr[-800:]}

    timed("smoke", t)
    report["seconds"] = steps
    report["recovery_seconds"] = round(time.monotonic() - recovery, 1)
    report["backup_age_when_back_seconds"] = round(time.monotonic() - began, 1)

    s = report["smoke"]
    ok = (
        not mismatches
        and report["migrate_check"] == "pass"
        and report["django_check"] == "pass"
        and s.get("healthz") == 200
        and s.get("readyz") == 200
        and s.get("products_status") == 200
        and not file_mismatches
        and (not args.login_email or (
            s.get("login_status") == s.get("past_order_status") == s.get("invoice_status") == 200
            and s.get("other_customer_order_status") == 404
            and (not files or s.get("invoice_same_as_restored_file"))
        ))
    )
    report["result"] = "PASS" if ok else "FAIL"
    report["finished"] = dt.datetime.now(dt.UTC).isoformat()
    Path(args.report).write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps({k: report[k] for k in ("result", "tables", "rows", "count_mismatches", "migrate_check",
                                             "django_check", "key_table_rows", "seconds",
                                             "recovery_seconds", "files", "file_mismatches")
                      if k in report}, indent=2))
    print("smoke:", json.dumps(s))
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
