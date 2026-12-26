"""Regenerate the ERD page in docs/06-database from the Django models (do not edit it by hand).

    cd backend && python scripts/generate_erd.py            # writes the page
    cd backend && python scripts/generate_erd.py --check    # exit 1 if the file is stale

Sections: one Mermaid ER diagram per domain (every local model, its primary key, foreign
keys and money columns), the integrity decision for every cross-app reference (real
foreign keys and the soft integer links from common.integrity), and the full inventory of
database constraints per model.
"""

from __future__ import annotations

import os
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings.test")

import django  # noqa: E402

django.setup()

from django.apps import apps  # noqa: E402
from django.conf import settings  # noqa: E402
from django.db import models  # noqa: E402

from common.integrity import SOFT_LINKS, USER  # noqa: E402

OUT = Path(settings.BASE_DIR).parent / "docs" / "06-database" / "ENTITY_RELATIONSHIP_DIAGRAM.md"

DOMAINS: dict[str, tuple[str, ...]] = {
    "Identity, audit and platform": (
        "accounts",
        "audit",
        "events",
        "common",
        "notifications",
    ),
    "Catalogue, content and media": ("catalog", "cms", "editorial", "banners", "media_master"),
    "Pricing, tax and promotions": ("pricing", "tax", "promotions"),
    "Storefront commerce": (
        "cart",
        "checkout",
        "orders",
        "payments",
        "invoices",
        "accounting",
        "returns",
        "shipping",
    ),
    "Inventory, warehouse and procurement": ("inventory",),
    "Custom printing and manufacturing": ("printing", "quotations", "manufacturing"),
    "Labels and label printing": ("labels", "labelprint"),
    "B2B and support": ("b2b", "support", "reviews"),
}

MONEY_HINTS = ("_inr", "price", "amount", "cost", "total", "subtotal", "discount", "tax")


def local_models() -> list[type[models.Model]]:
    base = Path(settings.BASE_DIR).resolve()
    out: list[type[models.Model]] = []
    for cfg in apps.get_app_configs():
        if Path(cfg.path).resolve().parent == base:
            out.extend(cfg.get_models())
    return out


def ent(model: type[models.Model]) -> str:
    return f"{model._meta.app_label}_{model.__name__}"


def col_type(field: models.Field) -> str:  # type: ignore[type-arg]
    t = field.get_internal_type()
    return {
        "BigAutoField": "bigint",
        "AutoField": "int",
        "UUIDField": "uuid",
        "ForeignKey": "ref",
        "OneToOneField": "ref",
        "DecimalField": "decimal",
    }.get(t, t.replace("Field", "").lower() or "field")


def diagram(app_labels: tuple[str, ...], all_models: list[type[models.Model]]) -> str:
    lines = ["```mermaid", "erDiagram"]
    rels = []
    for m in all_models:
        if m._meta.app_label not in app_labels:
            continue
        lines.append(f"    {ent(m)} {{")
        for f in m._meta.concrete_fields:  # type: ignore[attr-defined]
            key = ""
            if f.primary_key:
                key = " PK"
            elif f.is_relation:
                key = " FK"
            money = isinstance(f, models.DecimalField) and any(h in f.name for h in MONEY_HINTS)
            if key or money or f.name.endswith("_id"):
                lines.append(f"        {col_type(f)} {f.column}{key}")
            if f.is_relation and f.related_model is not None:
                target = f.related_model
                card = "|o" if f.null else "||"
                left = "|o" if isinstance(f, models.OneToOneField) else "}o"
                rels.append(f'    {ent(m)} {left}--{card} {ent(target)} : "{f.name}"')
        lines.append("    }")
    lines.extend(sorted(set(rels)))
    lines.append("```")
    return "\n".join(lines)


def cross_app_fk_rows(all_models: list[type[models.Model]]) -> list[str]:
    rows = []
    user_model = apps.get_model(settings.AUTH_USER_MODEL)
    for m in all_models:
        for f in m._meta.concrete_fields:  # type: ignore[attr-defined]
            if not f.is_relation or f.related_model is None:
                continue
            target = f.related_model
            if target._meta.app_label == m._meta.app_label:
                continue
            if target is user_model and m._meta.app_label != "accounts":
                tgt = "accounts.User"
            else:
                tgt = f"{target._meta.app_label}.{target.__name__}"
            on_delete = f.remote_field.on_delete.__name__
            rows.append(
                f"| `{m._meta.app_label}.{m.__name__}.{f.name}` | {tgt} | Foreign key "
                f"({on_delete}{', nullable' if f.null else ''}) | Enforced by PostgreSQL |"
            )
    return sorted(rows)


def soft_rows() -> list[str]:
    rows = []
    for link in SOFT_LINKS:
        tgt = "accounts.User" if link.target == USER else link.target
        rows.append(
            f"| `{link.model}.{link.field}` | {tgt} | Soft integer link | {link.reason} "
            "Daily orphan check (`check-soft-link-orphans`). |"
        )
    return sorted(rows)


def constraint_rows(all_models: list[type[models.Model]]) -> list[str]:
    rows = []
    for m in all_models:
        names = [c.name for c in m._meta.constraints]
        uniq = [",".join(u) for u in m._meta.unique_together]
        if names or uniq:
            parts = [f"`{n}`" for n in names] + [f"unique({u})" for u in uniq]
            label = f"{m._meta.app_label}.{m.__name__}"
            rows.append(f"| `{label}` | {len(parts)} | {', '.join(parts)} |")
    return rows


def render() -> str:
    all_models = sorted(local_models(), key=lambda m: (m._meta.app_label, m.__name__))
    by_app: dict[str, int] = defaultdict(int)
    for m in all_models:
        by_app[m._meta.app_label] += 1
    covered = {a for labels in DOMAINS.values() for a in labels}
    missing = sorted(set(by_app) - covered)
    if missing:
        raise SystemExit(f"Apps missing from DOMAINS: {missing}")
    n_constraints = sum(len(m._meta.constraints) for m in all_models)

    out = [
        "# Database ERD",
        "",
        "> Generated by `backend/scripts/generate_erd.py` from the Django models. Do not edit "
        "by hand; re-run the script after any model change (CI runs it with `--check`).",
        "",
        f"* Apps with models: **{len(by_app)}**",
        f"* Models: **{len(all_models)}**",
        f"* Named database constraints (CHECK / partial UNIQUE): **{n_constraints}**",
        "* Database: PostgreSQL 16 in CI (verified locally on PostgreSQL 17.4).",
        "* Triggers (PostgreSQL only): `refund_total_lte_paid` (sum of refunds per payment "
        "<= amount paid) and `creditnote_total_lte_invoice` (sum of credit notes per invoice "
        "<= invoice total).",
        "* Stock single source of truth: `InventoryLevel` / `InventoryReservation` / "
        "`InventoryMovement`. Legacy `StockLevel` / `StockMovement` / `StockReservation` are "
        "frozen read-only (data copied by `inventory.0005_f1_merge_legacy_stock`).",
        "",
        "## Models per app",
        "",
        "| App | Models |",
        "| --- | ---: |",
        *[f"| `{a}` | {n} |" for a, n in sorted(by_app.items())],
        "",
    ]
    for title, labels in DOMAINS.items():
        names = ", ".join(f"`{a}`" for a in labels)
        out += [f"## {title}", "", f"Apps: {names}", "", diagram(labels, all_models), ""]
    out += [
        "## Cross-app references and integrity decisions",
        "",
        "Money and legal records reference their parents with real foreign keys "
        "(`PROTECT`, so an order with payments, invoices, refunds, shipments or returns "
        "cannot be deleted). Records that must outlive a user account use `SET_NULL` and "
        "keep a name/e-mail snapshot. The remaining integer links are intentional and are "
        "checked daily for orphans.",
        "",
        "| Reference | Target | Kind | Decision |",
        "| --- | --- | --- | --- |",
        *cross_app_fk_rows(all_models),
        *soft_rows(),
        "",
        "## Constraint inventory",
        "",
        "| Model | Count | Constraints |",
        "| --- | ---: | --- |",
        *constraint_rows(all_models),
        "",
    ]
    return "\n".join(out)


def main() -> None:
    text = render()
    if "--check" in sys.argv:
        current = OUT.read_text(encoding="utf-8") if OUT.exists() else ""
        if current != text:
            print(f"{OUT} is stale: run backend/scripts/generate_erd.py")
            raise SystemExit(1)
        print("ERD up to date.")
        return
    OUT.write_text(text, encoding="utf-8", newline="\n")
    print(f"Wrote {OUT} ({len(text.splitlines())} lines)")


if __name__ == "__main__":
    main()
