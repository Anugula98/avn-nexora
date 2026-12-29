"""Small factories for tests that need *real* parent rows.

Since F1, payments, invoices, refunds, shipments, returns, warranty registrations, coupon
redemptions and order lines reference their parents through database foreign keys, so a
test can no longer point at an order or variant id that does not exist.
"""

from __future__ import annotations

import io
import uuid
from decimal import Decimal
from typing import Any

from django.apps import apps
from django.core.files.uploadedfile import SimpleUploadedFile
from PIL import Image


def make_variant(price: str = "100.00", **extra: Any) -> Any:
    # apps.get_model keeps common/ free of direct cross-app model imports (modular monolith).
    Brand = apps.get_model("catalog", "Brand")
    Category = apps.get_model("catalog", "Category")
    Product = apps.get_model("catalog", "Product")
    ProductVariant = apps.get_model("catalog", "ProductVariant")

    tag = uuid.uuid4().hex[:8]
    brand = Brand.objects.create(name=f"TB-{tag}", slug=f"tb-{tag}")
    cat = Category.objects.create(name=f"TC-{tag}", slug=f"tc-{tag}")
    prod = Product.objects.create(name=f"TP-{tag}", slug=f"tp-{tag}", brand=brand, category=cat)
    return ProductVariant.objects.create(
        product=prod, sku=f"T-{tag}", title="Std", price_inr=Decimal(price), **extra
    )


def give_stock(variant_id: int, quantity: int = 100) -> Any:
    """Put stock of a variant into a warehouse of its own."""
    tag = uuid.uuid4().hex[:8]
    warehouse = apps.get_model("inventory", "Warehouse").objects.create(
        name=f"TW-{tag}", code=f"TW-{tag}"
    )
    return apps.get_model("inventory", "InventoryLevel").objects.create(
        variant_id=variant_id, warehouse=warehouse, quantity_on_hand=quantity
    )


def make_order(subtotal: str = "1000.00", tax: str = "0.00", **extra: Any) -> Any:
    Order = apps.get_model("orders", "Order")

    sub, tx = Decimal(subtotal), Decimal(tax)
    extra.setdefault("customer_email", f"t-{uuid.uuid4().hex[:6]}@demo.avnnexora.invalid")
    return Order.objects.create(subtotal_inr=sub, tax_inr=tx, total_inr=sub + tx, **extra)


def png_file(name: str = "picture.png") -> Any:
    """An upload that is a real picture; the upload checks refuse anything else."""
    data = io.BytesIO()
    Image.new("RGB", (16, 16), color=(6, 182, 212)).save(data, format="PNG")
    return SimpleUploadedFile(name, data.getvalue(), content_type="image/png")


def pdf_text(pdf: bytes) -> str:
    """The words of a PDF, as a reader finds them."""
    from pypdf import PdfReader

    return "\n".join(page.extract_text() for page in PdfReader(io.BytesIO(pdf)).pages)
