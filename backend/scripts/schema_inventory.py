"""Dump a schema inventory: models, money columns, constraints and integer cross-references.

Usage (from backend/):
    python scripts/schema_inventory.py > ../docs/f1_baseline/schema_inventory.json

The heuristics are intentionally simple and are documented here so the output can be
re-run after every schema change and diffed.

* A *money column* is any DecimalField whose name contains one of MONEY_HINTS.
* A *rate column* is any DecimalField whose name contains "rate" or "percent".
* An *integer reference* is an Integer/BigInteger/PositiveInteger field whose name ends in
  "_id" (it would be a ForeignKey if Django managed it) and that is not itself a ForeignKey.
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings.ci")

import django  # noqa: E402

django.setup()

from django.apps import apps  # noqa: E402
from django.db import models  # noqa: E402

MONEY_HINTS = (
    "price",
    "amount",
    "total",
    "subtotal",
    "discount",
    "tax",
    "cost",
    "fee",
    "paid",
    "refund",
    "_inr",
    "gst",
    "cgst",
    "sgst",
    "igst",
    "cess",
    "value",
    "charge",
    "balance",
    "credit",
)
INT_TYPES = (
    models.IntegerField,
    models.BigIntegerField,
    models.PositiveIntegerField,
    models.PositiveBigIntegerField,
)


def local_apps():
    base = Path(__file__).resolve().parents[1]
    for cfg in apps.get_app_configs():
        if Path(cfg.path).resolve().parent == base:
            yield cfg


def main() -> None:
    out: dict[str, dict] = {"apps": {}, "totals": {}}
    n_models = n_constraints = n_money = n_intref = 0
    for cfg in local_apps():
        app_entry = {}
        for model in cfg.get_models():
            meta = model._meta
            money, rates, intrefs = [], [], []
            for f in meta.get_fields():
                if not getattr(f, "concrete", False) or f.auto_created and not f.concrete:
                    continue
                if isinstance(f, models.DecimalField):
                    lname = f.name.lower()
                    if "rate" in lname or "percent" in lname:
                        rates.append(f.name)
                    elif any(h in lname for h in MONEY_HINTS):
                        money.append(f.name)
                if isinstance(f, INT_TYPES) and not f.is_relation and f.name.endswith("_id"):
                    intrefs.append(f.name)
            constraints = [{"name": c.name, "type": type(c).__name__} for c in meta.constraints]
            app_entry[model.__name__] = {
                "table": meta.db_table,
                "money_columns": money,
                "rate_columns": rates,
                "integer_refs": intrefs,
                "constraints": constraints,
                "unique_together": [list(u) for u in meta.unique_together],
            }
            n_models += 1
            n_constraints += len(constraints)
            n_money += len(money)
            n_intref += len(intrefs)
        out["apps"][cfg.label] = app_entry
    out["totals"] = {
        "apps": len(out["apps"]),
        "models": n_models,
        "constraints": n_constraints,
        "money_columns": n_money,
        "integer_refs": n_intref,
    }
    json.dump(out, sys.stdout, indent=2, sort_keys=True)


if __name__ == "__main__":
    main()
