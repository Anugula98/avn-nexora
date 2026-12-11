"""Backup-and-restore drill: prove a backup can be restored into a clean database and used.

    python scripts/ops/restore_drill.py --source avn_nexora --target avn_nexora_restore_drill

Steps, each of which must pass:
  1. pg_dump the source database (custom format) to a file.
  2. Create the target database from scratch (it must not already exist, unless --replace)
     and pg_restore the dump into it.
  3. Compare exact row counts for every table in the public schema.
  4. Against the restored database: `migrate --check` (nothing unapplied) and `check`.
  5. Smoke checks through Django's test client: /healthz, /readyz, the product list, a demo
     customer can sign in (when --login-email/--login-password are given), and every order and
     invoice row can be read through the ORM.

Connection settings come from POSTGRES_HOST/PORT/USER/PASSWORD (the password is never
printed). pg_dump/pg_restore/psql are taken from PATH, or from PG_BIN.
Writes a JSON report (--report) with the date, versions, counts and results.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import shutil
import subprocess
import sys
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
    env = {**pg_env(), "POSTGRES_DB": db, "DJANGO_SETTINGS_MODULE": "config.settings.ci", **(extra_env or {})}
    return subprocess.run([sys.executable, "manage.py", *args], cwd=BACKEND, env=env,
                          capture_output=True, text=True)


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
    ap.add_argument("--login-password")
    args = ap.parse_args()
    if args.source == args.target:
        sys.exit("source and target must differ")

    report: dict = {"started": dt.datetime.now(dt.UTC).isoformat(), "source": args.source, "target": args.target}
    report["server_version"] = psql("SHOW server_version")
    report["pg_dump_version"] = subprocess.run([tool("pg_dump"), "--version"], capture_output=True, text=True).stdout.strip()

    dump = Path(args.dump)
    dump.parent.mkdir(parents=True, exist_ok=True)
    print(f"1. pg_dump {args.source} -> {dump}")
    subprocess.run([tool("pg_dump"), "-Fc", "--no-owner", "--no-privileges", "-d", args.source, "-f", str(dump)],
                   env=pg_env(), check=True)
    report["dump_bytes"] = dump.stat().st_size

    exists = psql(f"SELECT 1 FROM pg_database WHERE datname = '{args.target}'")
    if exists:
        if not args.replace:
            sys.exit(f"target database {args.target} already exists (pass --replace to drop it)")
        psql(f'DROP DATABASE "{args.target}" WITH (FORCE)')
    print(f"2. create {args.target} and pg_restore")
    psql(f'CREATE DATABASE "{args.target}"')
    subprocess.run([tool("pg_restore"), "--no-owner", "--no-privileges", "--exit-on-error", "-d", args.target, str(dump)],
                   env=pg_env(), check=True)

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

    print("5. smoke checks")
    extra = {"DJANGO_ALLOWED_HOSTS": "testserver,localhost"}
    if args.login_email:
        extra |= {"DRILL_LOGIN_EMAIL": args.login_email, "DRILL_LOGIN_PASSWORD": args.login_password or ""}
    smoke = django(["shell", "-c", SMOKE], args.target, extra_env=extra)
    line = next((ln for ln in smoke.stdout.splitlines() if ln.startswith("SMOKE_JSON=")), None)
    report["smoke"] = json.loads(line.split("=", 1)[1]) if line else {"error": smoke.stderr[-800:]}

    s = report["smoke"]
    ok = (
        not mismatches
        and report["migrate_check"] == "pass"
        and report["django_check"] == "pass"
        and s.get("healthz") == 200
        and s.get("readyz") == 200
        and s.get("products_status") == 200
        and (not args.login_email or s.get("login_status") == 200)
    )
    report["result"] = "PASS" if ok else "FAIL"
    report["finished"] = dt.datetime.now(dt.UTC).isoformat()
    Path(args.report).write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps({k: report[k] for k in ("result", "tables", "rows", "count_mismatches", "migrate_check",
                                             "django_check", "key_table_rows")}, indent=2))
    print("smoke:", json.dumps(s))
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
