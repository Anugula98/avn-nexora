"""Scan logs and stored data for secrets and card data.

    python scripts/ops/secret_scan.py --log backups/e2e_stack_full.log --db avn_nexora_e2e \
        --known-secret-file frontend/e2e/fixtures/demo-users.json:password

Looks for, in every log file given and in every text/JSON column of the database (except the
password-hash column of accounts_user):
  * known secrets: values read from --known-secret-file FILE:KEY (e.g. the demo password used
    by the e2e run, so a logged password is found by value, not by guessing);
  * payment card numbers: 13-19 digit runs (spaces/dashes allowed) that pass the Luhn check;
  * CVV/CVC values next to their label;
  * credentials: Razorpay keys (rzp_live_/rzp_test_ followed by a key), Bearer tokens, JWTs,
    private-key blocks, AWS access keys, Django password hashes, "password": "<value>" pairs.

Matches are reported by location and kind, with the value masked. Exit code 1 if anything is
found. Connection settings come from POSTGRES_* (the password is never printed).
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
from pathlib import Path

PATTERNS = {
    "razorpay_key": re.compile(r"rzp_(?:live|test)_[A-Za-z0-9]{10,}"),
    "bearer_token": re.compile(r"Bearer\s+[A-Za-z0-9._~+/=-]{20,}"),
    "jwt": re.compile(r"eyJ[A-Za-z0-9_-]{10,}\.eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}"),
    "private_key": re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----"),
    "aws_access_key": re.compile(r"\bAKIA[0-9A-Z]{16}\b"),
    "django_password_hash": re.compile(r"\b(?:pbkdf2_sha256|argon2|bcrypt_sha256|scrypt)\$[^\s\"']{20,}"),
    "password_value": re.compile(r"""["']?(?:password|passwd|new_password|old_password)["']?\s*[:=]\s*["'](?!\*+["'])[^"']{4,}["']""", re.I),
    "cvv": re.compile(r"\b(?:cvv|cvc|cvv2|card_?code)\b[\"']?\s*[:=]\s*[\"']?\d{3,4}\b", re.I),
}
CARD = re.compile(r"(?<![\d.])(?:\d[ -]?){12,18}\d(?![\d.])")


def luhn(digits: str) -> bool:
    total, parity = 0, len(digits) % 2
    for i, ch in enumerate(digits):
        d = int(ch)
        if i % 2 == parity:
            d *= 2
            if d > 9:
                d -= 9
        total += d
    return total % 10 == 0


def mask(value: str) -> str:
    value = value.strip()
    return value[:4] + "..." + value[-2:] if len(value) > 8 else "..."


def scan_text(text: str, known: list[str]) -> list[tuple[str, str]]:
    found = []
    for secret in known:
        if secret and secret in text:
            found.append(("known_secret", mask(secret)))
    for kind, rx in PATTERNS.items():
        found += [(kind, mask(m.group(0))) for m in rx.finditer(text)]
    for m in CARD.finditer(text):
        digits = re.sub(r"\D", "", m.group(0))
        # Card numbers start 2-6; skip timestamps, order ids and other long numbers that are not.
        if 13 <= len(digits) <= 19 and digits[0] in "23456" and luhn(digits):
            found.append(("card_number", mask(digits)))
    return found


def psql(sql: str, db: str) -> str:
    env = {**os.environ, "PGHOST": os.environ.get("POSTGRES_HOST", "localhost"),
           "PGPORT": os.environ.get("POSTGRES_PORT", "5432"),
           "PGUSER": os.environ.get("POSTGRES_USER", "postgres"),
           "PGPASSWORD": os.environ.get("POSTGRES_PASSWORD", "")}
    psql_bin = os.environ.get("PSQL", "psql")
    out = subprocess.run([psql_bin, "-X", "-q", "-At", "-F", "\t", "-d", db, "-c", sql],
                         env=env, check=True, capture_output=True, text=True, encoding="utf-8")
    return out.stdout


def scan_db(db: str, known: list[str]) -> tuple[dict, int]:
    cols = psql(
        "SELECT table_name, column_name FROM information_schema.columns "
        "WHERE table_schema='public' AND data_type IN ('text','character varying','json','jsonb') "
        "ORDER BY 1, 2", db).splitlines()
    findings: dict[str, list] = {}
    scanned = 0
    for line in cols:
        table, column = line.split("\t")
        if (table, column) == ("accounts_user", "password"):
            continue  # the one place a password hash belongs
        text = psql(f'SELECT "{column}"::text FROM public."{table}" WHERE "{column}" IS NOT NULL', db)
        scanned += 1
        hits = scan_text(text, known)
        if hits:
            findings[f"{table}.{column}"] = hits
    return findings, scanned


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--log", action="append", default=[])
    ap.add_argument("--db")
    ap.add_argument("--known-secret-file", action="append", default=[], help="FILE:KEY (JSON)")
    ap.add_argument("--report")
    args = ap.parse_args()

    known = []
    for spec in args.known_secret_file:
        path, key = spec.rsplit(":", 1)
        known.append(str(json.loads(Path(path).read_text(encoding="utf-8"))[key]))

    report: dict = {"logs": {}, "db": None}
    for log in args.log:
        text = Path(log).read_text(encoding="utf-8", errors="replace")
        report["logs"][log] = {"lines": text.count("\n"), "findings": scan_text(text, known)}
    if args.db:
        findings, scanned = scan_db(args.db, known)
        report["db"] = {"database": args.db, "columns_scanned": scanned, "findings": findings}

    total = sum(len(v["findings"]) for v in report["logs"].values())
    total += sum(len(v) for v in (report["db"] or {}).get("findings", {}).values())
    report["total_findings"] = total
    out = json.dumps(report, indent=2, ensure_ascii=False)
    if args.report:
        Path(args.report).write_text(out, encoding="utf-8")
    print(out)
    sys.exit(1 if total else 0)


if __name__ == "__main__":
    main()
