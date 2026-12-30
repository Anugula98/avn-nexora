from __future__ import annotations

import csv
import io
import re
import uuid
from collections.abc import Iterable
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from pathlib import Path
from typing import Any

from django.conf import settings
from django.contrib.postgres.search import SearchQuery, SearchRank, SearchVector
from django.core.cache import cache
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import UploadedFile
from django.db import connection, transaction
from django.db.models import (
    Case,
    Exists,
    F,
    IntegerField,
    Min,
    OuterRef,
    Prefetch,
    Q,
    QuerySet,
    Value,
    When,
)
from django.utils.text import slugify

from audit.services import record_audit_event
from catalog.attribute_services import (
    get_dynamic_attribute_facets as get_dynamic_attribute_facets,
)
from catalog.attribute_services import (
    get_or_create_attribute_definition,
    resolve_product_attributes,
    validate_attribute_value,
)
from catalog.attribute_services import (
    group_resolved_attributes as group_resolved_attributes,
)
from catalog.attribute_services import (
    validate_required_attributes as validate_required_attributes,
)
from catalog.compatibility_services import invalidate_compatibility_cache
from catalog.models import (
    AttributeDefinition,
    AttributeValue,
    Brand,
    Category,
    Product,
    ProductVariant,
    VariantAttributeValue,
)
from catalog.tasks import generate_responsive_media
from checkout.sellers import charges_gst, sales_gst_rate
from common.cloudinary_storage import catalog_image_url
from common.media_service import MediaService, MediaServiceError
from common.queueing import enqueue
from common.upload_checks import UploadRejectedError, check_picture
from media_master.library import asset_for_url
from media_master.models import MediaLink
from media_master.services import validate_remote_url

ALLOWED_IMAGE_TYPES = {"image/jpeg", "image/png", "image/webp"}
MAX_IMAGE_SIZE_BYTES = 5 * 1024 * 1024
CATALOG_ATTRIBUTE_FILTERS = {
    "diameter", "spool_weight", "finish", "technology", "build_volume",
    "nozzle_size", "supported_materials", "enclosure",
}


def get_variant_info(variant_id: int) -> dict[str, Any] | None:
    """Return variant details for cross-app consumers without exposing models."""
    variant = (
        ProductVariant.objects.select_related("product")
        .filter(pk=variant_id, is_active=True, product__is_active=True)
        .first()
    )
    if variant is None:
        return None
    return {
        "id": variant.pk,
        "product_id": variant.product_id,
        "product_name": variant.product.name,
        "product_slug": variant.product.slug,
        "product_type": variant.product.product_type,
        "sku": variant.sku,
        "title": variant.title,
        "price_inr": variant.price_inr,
        "gst_rate": sales_gst_rate(variant.gst_rate),
        "hsn_code": variant.hsn_code,
        "personal_text_label": variant.product.personal_text_label,
        "personal_text_max": variant.product.personal_text_max,
    }


def get_variant_pictures(variant_ids: list[int]) -> dict[int, dict[str, str]]:
    """For each variant its product type and a small picture ("" without one)."""
    variants = (
        ProductVariant.objects.filter(pk__in=variant_ids)
        .select_related("product")
        .prefetch_related("product__media_links__media_asset")
    )
    return {
        v.pk: {"product_type": v.product.product_type, "image_url": v.picture_url()}
        for v in variants
    }


def get_variants_by_ids(variant_ids: list[int]) -> dict[int, dict[str, Any]]:
    """Batch-fetch variant metadata by IDs."""
    gst = charges_gst()
    variants = ProductVariant.objects.select_related(
        "product__brand", "product__category__parent"
    ).filter(pk__in=variant_ids)
    return {
        v.pk: {
            "id": v.pk,
            "product_id": v.product_id,
            "product_name": v.product.name,
            "product_slug": v.product.slug,
            "sku": v.sku,
            "title": v.title,
            "price_inr": v.price_inr,
            "gst_rate": sales_gst_rate(v.gst_rate, gst=gst),
            "hsn_code": v.hsn_code,
            "colour_hex": v.colour_hex,
            "personal_text_label": v.product.personal_text_label,
            "personal_text_max": v.product.personal_text_max,
            "is_active": v.is_active and v.product.is_active,
            "brand_slug": v.product.brand.slug,
            "category_slug": v.product.category.slug,
            "parent_category_slug": (
                v.product.category.parent.slug if v.product.category.parent else ""
            ),
            "weight_grams": v.shipping_weight_grams,
            "lead_time_days": v.product.lead_time_days,
        }
        for v in variants
    }


def _with_gst(price: Decimal, rate: Decimal) -> Decimal:
    return (price * (100 + sales_gst_rate(rate)) / 100).quantize(Decimal("0.01"), ROUND_HALF_UP)


def get_variant_label_data(variant_id: int) -> dict[str, Any] | None:
    """What a printed label needs for one variant, or None if it does not exist.

    Unlike ``get_variant_info`` this includes inactive variants (an old stock still needs
    labels), the brand and the MRP.
    """
    variant = (
        ProductVariant.objects.select_related("product", "product__brand")
        .filter(pk=variant_id)
        .first()
    )
    if variant is None:
        return None
    return {
        "id": variant.pk,
        "sku": variant.sku,
        "brand_name": variant.product.brand.name,
        "product_name": variant.product.name,
        "product_type": variant.product.product_type,
        "variant_name": variant.title,
        "hsn_code": variant.hsn_code,
        "mrp_inr": variant.mrp_inr,
        # What a customer pays: the MRP on the label must not be below it.
        "selling_price_inr": _with_gst(variant.effective_price_inr, variant.gst_rate),
        "is_active": variant.is_active and variant.product.is_active,
    }


def search_variants_for_labels(query: str, limit: int = 20) -> list[dict[str, Any]]:
    """Variants whose SKU, title or product name contains ``query`` (or whose id it is).

    For staff screens that print labels: inactive variants are included (old stock still
    needs labels) and are listed after active ones.
    """
    q = query.strip()[:100]
    if not q:
        return []
    match = Q(sku__icontains=q) | Q(title__icontains=q) | Q(product__name__icontains=q)
    if q.isdigit():
        match |= Q(pk=int(q))
    variants = (
        ProductVariant.objects.select_related("product", "product__brand")
        .filter(match)
        .order_by("-is_active", "-product__is_active", "sku", "pk")[: max(1, min(limit, 50))]
    )
    return [
        {
            "id": v.pk,
            "sku": v.sku,
            "product_name": v.product.name,
            "variant_name": v.title,
            "brand_name": v.product.brand.name,
            "is_active": v.is_active and v.product.is_active,
        }
        for v in variants
    ]


def get_variant_id_by_sku(sku: str) -> int | None:
    """Resolve a ProductVariant primary key by SKU without exposing models."""
    v = ProductVariant.objects.filter(sku=sku).values_list("pk", flat=True).first()
    return int(v) if v is not None else None


def get_variant_sku_map() -> dict[int, str]:
    """Return a mapping of variant_id -> SKU string."""
    return {
        int(pk): str(sku)
        for pk, sku in ProductVariant.objects.values_list("pk", "sku")
    }


def get_all_variant_policy_inputs() -> list[dict[str, str]]:
    """Return SKU and product metadata for inventory policy/review generation."""
    variants = ProductVariant.objects.select_related("product").order_by("sku")
    return [
        {
            "sku": v.sku,
            "product_type": v.product.product_type,
            "product_name": v.product.name,
            "variant_title": v.title,
        }
        for v in variants
    ]


def update_product_search_vector(product_id: int) -> None:
    """Populate PostgreSQL SearchVector for a product."""
    if connection.vendor != "postgresql":
        return
    Product.objects.filter(pk=product_id).update(
        search_vector=(
            SearchVector("name", weight="A")
            + SearchVector("short_description", weight="B")
            + SearchVector("description", weight="C")
        )
    )


def public_products() -> QuerySet[Product]:
    products = Product.objects.filter(is_active=True)
    # Demo rows stay out of production. Development shows them, and so does the e2e stack
    # (config.settings.e2e), which runs with DEBUG off.
    show_demo = settings.DEBUG or getattr(settings, "SHOW_DEMO_PRODUCTS", False)
    return products if show_demo else products.filter(is_demo=False)


def _name_match(q: str) -> Case:
    """0 when the name has the words as whole words, so that “pla” finds PLA+ before a planter."""
    return Case(
        When(name__iregex=rf"(^|\s){re.escape(q)}([\s+]|$)", then=Value(0)),
        When(name__icontains=q, then=Value(1)),
        default=Value(2),
        output_field=IntegerField(),
    )


def _sold_out() -> Case:
    """0 when the shop can sell at least one variant now, else 1."""
    from inventory.services import get_in_stock_variant_ids

    return Case(
        When(
            Exists(ProductVariant.objects.filter(
                product_id=OuterRef("pk"), is_active=True, pk__in=get_in_stock_variant_ids(),
            )),
            then=Value(0),
        ),
        default=Value(1),
        output_field=IntegerField(),
    )


def search_products(params: dict[str, Any]) -> QuerySet[Product]:
    """Search and filter active products with bounded prefetches (no N+1)."""
    qs = (
        public_products()
        .select_related("brand", "category")
        .prefetch_related(
            Prefetch("variants", queryset=ProductVariant.objects.filter(is_active=True)),
            "variants__selling_prices",
            "media_links__media_asset",
            "attributes__definition",
        )
    )

    q = str(params.get("q", "")).strip()
    if q:
        if connection.vendor == "postgresql":
            query = SearchQuery(q, search_type="plain")
            qs = (
                qs.annotate(rank=SearchRank("search_vector", query))
                .filter(
                    Q(search_vector=query)
                    | Q(name__icontains=q)
                    | Q(variants__sku__icontains=q)
                    | Q(
                        attributes__definition__is_searchable=True,
                        attributes__value__icontains=q,
                    )
                )
                .distinct()
            )
        else:
            qs = qs.filter(
                Q(name__icontains=q)
                | Q(short_description__icontains=q)
                | Q(description__icontains=q)
                | Q(brand__name__icontains=q)
                | Q(variants__sku__icontains=q)
                | Q(
                    attributes__definition__is_searchable=True,
                    attributes__value__icontains=q,
                )
            ).distinct()

    if category := str(params.get("category", "")).strip():
        qs = qs.filter(Q(category__slug=category) | Q(category__parent__slug=category))

    if brand := str(params.get("brand", "")).strip():
        qs = qs.filter(brand__slug=brand)

    if product_type := str(params.get("product_type", "")).strip():
        qs = qs.filter(product_type=product_type)

    variant_filters: dict[str, Any] = {}
    for field in ("material", "colour"):
        if value := str(params.get(field, "")).strip():
            variant_filters[f"{field}__iexact"] = value

    for parameter, lookup in (("min_price", "gte"), ("max_price", "lte")):
        if raw_price := params.get(parameter):
            try:
                price = Decimal(str(raw_price))
            except InvalidOperation:
                continue
            if price.is_finite() and 0 <= price <= 9999999999:
                # Customers see and type prices with GST.
                variant_filters[f"price_inr__{lookup}"] = (
                    price * 100 / (100 + F("gst_rate")) if charges_gst() else price
                )

    only_in_stock = str(params.get("in_stock", "")).lower() in ("true", "1", "yes")
    if only_in_stock:
        from inventory.services import get_in_stock_variant_ids

        variant_filters["pk__in"] = get_in_stock_variant_ids()

    if variant_filters:
        qs = qs.filter(Exists(ProductVariant.objects.filter(
            product_id=OuterRef("pk"), is_active=True, **variant_filters,
        )))

    filterable_defs = {
        code: data_type
        for code, data_type in AttributeDefinition.objects.filter(
            is_active=True, is_filterable=True
        ).values_list("code", "data_type")
    }
    for legacy_code in CATALOG_ATTRIBUTE_FILTERS:
        filterable_defs.setdefault(legacy_code, AttributeDefinition.DATA_TYPE_TEXT)

    for code in sorted(filterable_defs):
        data_type = filterable_defs[code]
        if value := str(params.get(code, "")).strip():
            if data_type == AttributeDefinition.DATA_TYPE_MULTI_SELECT:
                qs = qs.filter(
                    Exists(
                        AttributeValue.objects.filter(
                            product_id=OuterRef("pk"),
                            definition__code=code,
                            value__icontains=value,
                        )
                    )
                )
            else:
                qs = qs.filter(
                    Exists(
                        AttributeValue.objects.filter(
                            product_id=OuterRef("pk"),
                            definition__code=code,
                            value__iexact=value,
                        )
                    )
                )
        if data_type in (
            AttributeDefinition.DATA_TYPE_INTEGER,
            AttributeDefinition.DATA_TYPE_DECIMAL,
        ):
            raw_min = params.get(f"min_{code}")
            raw_max = params.get(f"max_{code}")
            if raw_min not in (None, "") or raw_max not in (None, ""):
                try:
                    min_num = Decimal(str(raw_min)) if raw_min not in (None, "") else None
                    max_num = Decimal(str(raw_max)) if raw_max not in (None, "") else None
                except InvalidOperation:
                    min_num = max_num = None
                if min_num is not None or max_num is not None:
                    matched_ids: list[int] = []
                    for pid, raw_val in AttributeValue.objects.filter(
                        definition__code=code
                    ).values_list("product_id", "value"):
                        try:
                            num = Decimal(str(raw_val).strip())
                        except (InvalidOperation, ValueError):
                            continue
                        if min_num is not None and num < min_num:
                            continue
                        if max_num is not None and num > max_num:
                            continue
                        matched_ids.append(pid)
                    qs = qs.filter(pk__in=matched_ids)

    ordering = params.get("sort")
    if ordering in ("price_asc", "price_desc"):
        qs = qs.annotate(min_price=Min("variants__price_inr", filter=Q(variants__is_active=True)))
        price_order = F("min_price").asc(nulls_last=True)
        if ordering == "price_desc":
            price_order = F("min_price").desc(nulls_last=True)
        qs = qs.order_by(price_order, "name", "pk")
    elif ordering == "newest":
        qs = qs.order_by("-created_at", "-pk")
    elif ordering == "name":
        qs = qs.order_by("name", "pk")
    elif q:
        # With the filter on, nothing in the list is sold out: no need to look it up again.
        ranked = ["-rank"] if connection.vendor == "postgresql" else []
        qs = qs.annotate(
            name_match=_name_match(q), sold_out=Value(0) if only_in_stock else _sold_out()
        ).order_by(
            "name_match", "sold_out", *ranked, "name", "pk"
        )
    else:
        # What can be bought comes first, and of that the filament.
        not_filament = Case(
            When(product_type=Product.TYPE_FILAMENT, then=Value(0)),
            default=Value(1),
            output_field=IntegerField(),
        )
        qs = qs.annotate(
            sold_out=Value(0) if only_in_stock else _sold_out(), not_filament=not_filament
        ).order_by(
            "sold_out", "not_filament", "-created_at", "name", "pk"
        )

    return qs.distinct()


def search_suggestions(query: str, limit: int = 8) -> list[dict[str, str]]:
    """Return autocomplete suggestions for partial search terms."""
    q = query.strip()[:100]
    if not q:
        return []
    products = (
        public_products()
        .filter(Q(name__icontains=q) | Q(variants__sku__icontains=q))
        .annotate(name_match=_name_match(q), sold_out=_sold_out())
        .order_by("name_match", "sold_out", "name", "pk")
        .distinct()[:limit]
    )
    return [{"name": p.name, "slug": p.slug, "product_type": p.product_type} for p in products]


def search_category_suggestions(query: str, limit: int = 4) -> list[dict[str, str]]:
    query = query.strip()[:100]
    if not query:
        return []
    listed = public_products().filter(
        Q(category_id=OuterRef("pk")) | Q(category__parent_id=OuterRef("pk")),
    )
    rows = (
        Category.objects.filter(is_active=True, name__icontains=query)
        .filter(Exists(listed))
        .order_by("name", "pk")
        .values("name", "slug")[:limit]
    )
    return [{"name": str(row["name"]), "slug": str(row["slug"])} for row in rows]


def compare_products(product_ids: list[int]) -> dict[str, Any]:
    """Compare 2 to 4 products of the same product_type with aligned attribute rows."""
    unique_ids = list(dict.fromkeys(product_ids))
    if len(unique_ids) < 2 or len(unique_ids) > 4:
        raise ValidationError("Select between 2 and 4 products to compare.")

    products = list(
        public_products().filter(pk__in=unique_ids)
        .select_related("brand", "category")
        .prefetch_related("variants", "attributes__definition", "media_links__media_asset")
    )
    if len(products) != len(unique_ids):
        raise ValidationError("One or more selected products were not found.")

    types = {p.product_type for p in products}
    if len(types) > 1:
        raise ValidationError("All compared products must be of the same product type.")

    product_map = {p.pk: p for p in products}
    ordered_products = [product_map[pid] for pid in unique_ids]

    resolved_by_product: dict[int, dict[str, dict[str, Any]]] = {}
    all_defs: dict[str, dict[str, Any]] = {}
    for prod in ordered_products:
        first_variant = prod.variants.first()
        resolved_list = resolve_product_attributes(prod, first_variant)
        resolved_map: dict[str, dict[str, Any]] = {}
        for item in resolved_list:
            if not item.get("is_comparable", True):
                continue
            resolved_map[item["code"]] = item
            all_defs.setdefault(
                item["code"],
                {
                    "code": item["code"],
                    "name": item["name"],
                    "unit": item["unit"],
                    "group_name": item["group_name"],
                    "group_position": item["group_position"],
                    "position": item["position"],
                },
            )
        resolved_by_product[prod.pk] = resolved_map

    sorted_defs = sorted(
        all_defs.values(),
        key=lambda d: (d["group_position"], d["position"], d["name"]),
    )
    rows = []
    for meta in sorted_defs:
        code = meta["code"]
        values = [
            str(resolved_by_product[prod.pk][code]["value"])
            if code in resolved_by_product[prod.pk]
            else "—"
            for prod in ordered_products
        ]
        rows.append(
            {
                "code": meta["code"],
                "name": meta["name"],
                "unit": meta["unit"],
                "group_name": meta["group_name"],
                "values": values,
            }
        )

    return {
        "product_type": ordered_products[0].product_type,
        "products": [
            {
                "id": p.pk,
                "name": p.name,
                "slug": p.slug,
                "brand": p.brand.name,
                "min_price_inr": str(
                    min((v.price_inr for v in p.variants.all()), default=Decimal("0.00"))
                ),
                "gst_rate": str(
                    sales_gst_rate(
                        min(
                            p.variants.all(), key=lambda v: v.price_inr
                        ).gst_rate
                        if p.variants.all()
                        else Decimal("0.00")
                    )
                ),
                "image_url": pictures[0].image_url if (pictures := p.gallery()) else "",
            }
            for p in ordered_products
        ],
        "attribute_rows": rows,
    }


def upload_product_media(
    *,
    product: Product,
    uploaded_file: UploadedFile,
    alt_text: str = "",
    is_primary: bool = False,
) -> MediaLink:
    """Validate and store product image in Cloudinary or local media, then trigger resizing."""
    content_type = getattr(uploaded_file, "content_type", "")
    if content_type not in ALLOWED_IMAGE_TYPES:
        raise ValidationError("Unsupported image type. Allowed: JPEG, PNG, WebP.")
    if (uploaded_file.size or 0) > MAX_IMAGE_SIZE_BYTES:
        raise ValidationError("Image size must not exceed 5 MB.")
    try:
        content, ext = check_picture(uploaded_file, max_bytes=MAX_IMAGE_SIZE_BYTES)
    except UploadRejectedError as exc:
        raise ValidationError(str(exc)) from exc

    thumb_url = ""
    medium_url = ""

    if MediaService.is_configured():
        try:
            uploaded = MediaService.upload_image(content, folder=f"products/{product.slug}")
        except MediaServiceError as exc:
            raise ValidationError(f"The upload failed: {exc}") from exc
        image_url = uploaded.secure_url
        thumb_url = catalog_image_url(uploaded.public_id, 300)
        medium_url = catalog_image_url(uploaded.public_id, 800)
    else:
        key = f"products/{product.slug}/{uuid.uuid4().hex}{ext}"
        dest_path = Path(settings.MEDIA_ROOT) / key
        dest_path.parent.mkdir(parents=True, exist_ok=True)
        dest_path.write_bytes(content)
        image_url = f"{settings.MEDIA_URL}{key}"

    asset = asset_for_url(
        image_url, name=product.name, thumb_url=thumb_url, medium_url=medium_url
    )
    media = MediaLink.objects.create(
        product=product,
        media_asset=asset,
        alt_text=alt_text or product.name,
        is_primary=is_primary,
    )
    enqueue(generate_responsive_media, asset.pk)
    return MediaLink.objects.select_related("media_asset").get(pk=media.pk)


PRODUCT_TEXT_COLUMNS = ("short_description", "description", "meta_title", "meta_description")
# At the end of the file, so that a file saved before they existed still fits.
PRODUCT_ORDER_COLUMNS = (
    "key_features",
    "dimensions_cm",
    "weight_grams",
    "lead_time_days",
    "made_to_order",
    "is_active",
)
# One size or finish can weigh, measure and look different from the rest of its product.
VARIANT_SHIPPING_COLUMNS = (
    "variant_weight_grams",
    "variant_dimensions_cm",
    "variant_image_url",
    "variant_image_is_illustration",
)
PRODUCT_ORIGIN_COLUMNS = ("country_of_origin", "manufacturer", "packer_importer")
PRODUCT_MAKER_COLUMN = "made_by_us"
_TRUE_CELLS = {"1", "true", "yes"}
_FALSE_CELLS = {"0", "false", "no"}


def product_order_cells(product: Product, variant: ProductVariant | None) -> list[str]:
    active = product.is_active and (variant is None or variant.is_active)
    return [
        product.key_features,
        product.dimensions_cm,
        "" if product.weight_grams is None else str(product.weight_grams),
        str(product.lead_time_days),
        "true" if product.made_to_order else "false",
        "true" if active else "false",
    ]


def variant_shipping_cells(variant: ProductVariant | None) -> list[str]:
    """Prefetch ``product__media_links__media_asset`` when reading several variants."""
    if variant is None:
        return ["", "", "", ""]
    own = next(
        (link for link in variant.product.gallery() if link.variant_id == variant.pk), None
    )
    return [
        "" if variant.weight_grams is None else str(variant.weight_grams),
        variant.dimensions_cm,
        own.media_asset.secure_url if own else "",
        ("true" if own.is_illustration else "false") if own else "",
    ]


def _whole_number(cell: str, column: str) -> int:
    number = _parse_decimal_cell(cell, column)
    if number < 0 or number != number.to_integral_value():
        raise ValueError(f"{column} must be a whole number (got {cell!r}).")
    return int(number)


def _variant_shipping_values(row: dict[str, Any]) -> dict[str, Any]:
    values: dict[str, Any] = {}
    if cell := (row.get("variant_weight_grams") or "").strip():
        values["weight_grams"] = _whole_number(cell, "variant_weight_grams")
    if text := (row.get("variant_dimensions_cm") or "").strip():
        if len(text) > 64:
            raise ValueError("variant_dimensions_cm is longer than 64 characters.")
        values["dimensions_cm"] = text
    return values


def _set_variant_picture(
    variant: ProductVariant, url: str, is_illustration: bool | None = None
) -> None:
    """Make the address the variant's main picture; the library entry is reused if it exists."""
    validate_remote_url(url, require_allowed_cloudinary_domain=False)
    asset = asset_for_url(url, name=f"{variant.product.name}: {variant.title}")
    if is_illustration is not None and asset.is_illustration != is_illustration:
        asset.is_illustration = is_illustration
        asset.save(update_fields=["is_illustration", "updated_at"])
    links = MediaLink.objects.filter(variant=variant)
    if links.filter(is_active=True, media_asset=asset).exists():
        return
    link = links.filter(is_active=True).order_by("-is_primary", "position", "pk").first()
    if link is None:
        link = MediaLink(variant=variant, media_role="gallery")
    link.media_asset = asset
    link.save()


def _order_values(row: dict[str, Any]) -> dict[str, Any]:
    """The filled-in PRODUCT_ORDER_COLUMNS of a row that belong to the product."""
    values: dict[str, Any] = {}
    for column in ("key_features", "dimensions_cm"):
        if text := (row.get(column) or "").strip():
            values[column] = text
    if len(values.get("dimensions_cm", "")) > 64:
        raise ValueError("dimensions_cm is longer than 64 characters.")
    for column in ("weight_grams", "lead_time_days"):
        if cell := (row.get(column) or "").strip():
            values[column] = _whole_number(cell, column)
    for column in ("made_to_order", PRODUCT_MAKER_COLUMN):
        if cell := (row.get(column) or "").strip().lower():
            if cell not in _TRUE_CELLS | _FALSE_CELLS:
                raise ValueError(f"{column} must be true or false (got {cell!r}).")
            values[column] = cell in _TRUE_CELLS
    return values


def export_products_csv() -> str:
    """Export all products and variants to CSV."""
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(
        [
            "product_slug",
            "product_name",
            "product_type",
            "brand",
            "category",
            "sku",
            "variant_title",
            "price_inr",
            "mrp_inr",
            "gst_rate",
            "hsn_code",
            "colour",
            "material",
            "image_url",
            "warranty_months",
            "is_featured",
            *PRODUCT_TEXT_COLUMNS,
            "colour_hex",
            *PRODUCT_ORDER_COLUMNS,
            *VARIANT_SHIPPING_COLUMNS,
            *PRODUCT_ORIGIN_COLUMNS,
            PRODUCT_MAKER_COLUMN,
        ]
    )
    variants = ProductVariant.objects.select_related(
        "product", "product__brand", "product__category"
    ).prefetch_related("product__media_links__media_asset")
    for v in variants:
        writer.writerow(
            [
                v.product.slug,
                v.product.name,
                v.product.product_type,
                v.product.brand.name,
                v.product.category.name,
                v.sku,
                v.title,
                str(v.price_inr),
                str(v.mrp_inr) if v.mrp_inr is not None else "",
                str(v.gst_rate),
                v.hsn_code,
                v.colour,
                v.material,
                v.product.image_url,
                str(v.product.warranty_months),
                "true" if v.product.is_featured else "false",
                *(getattr(v.product, column) for column in PRODUCT_TEXT_COLUMNS),
                v.colour_hex,
                *product_order_cells(v.product, v),
                *variant_shipping_cells(v),
                *(getattr(v.product, column) for column in PRODUCT_ORIGIN_COLUMNS),
                "true" if v.product.made_by_us else "false",
            ]
        )
    return output.getvalue()


def _parse_decimal_cell(raw: str, field_name: str) -> Decimal:
    cleaned = re.sub(r"[\s,\xa0₹$%]+|^(?:rs\.?|inr)\s*", "", raw.strip(), flags=re.IGNORECASE)
    if not cleaned:
        raise ValueError(f"{field_name} is required (got {raw!r}).")
    try:
        return Decimal(cleaned)
    except InvalidOperation as exc:
        raise ValueError(f"Invalid numeric value for {field_name}: {raw!r}") from exc


def import_products_csv(*, csv_text: str, actor: Any) -> dict[str, Any]:
    """Import products/variants from CSV, rejecting bad rows with clear errors.

    For a SKU that exists, a blank cell (or a missing column) keeps the stored value.
    """
    reader = csv.DictReader(io.StringIO(csv_text))
    valid_types = {choice[0] for choice in Product.PRODUCT_TYPES}
    created_count = 0
    errors: list[dict[str, Any]] = []
    brand_cache: dict[str, Brand] = {}
    category_cache: dict[str, Category] = {}

    for row_num, row in enumerate(reader, start=2):
        try:
            name = (row.get("product_name") or "").strip()
            product_type = (
                (row.get("product_type") or "").strip().lower().replace(" ", "_").replace("-", "_")
            )
            brand_name = (row.get("brand") or "").strip()
            category_name = (row.get("category") or "").strip()
            sku = (row.get("sku") or "").strip()
            variant_title = (row.get("variant_title") or "").strip() or "Standard"
            price_raw = (row.get("price_inr") or "").strip()
            mrp_raw = (row.get("mrp_inr") or "").strip()
            gst_raw = (row.get("gst_rate") or "").strip()
            hsn_code = (row.get("hsn_code") or "").strip()
            colour_hex = (row.get("colour_hex") or "").strip()
            texts = {
                c: (row.get(c) or "").strip()
                for c in (*PRODUCT_TEXT_COLUMNS, *PRODUCT_ORIGIN_COLUMNS)
            }
            image_url = (row.get("image_url") or "").strip()
            warranty_raw = (row.get("warranty_months") or "").strip()
            featured_raw = (row.get("is_featured") or "").strip().lower()

            if not name or not brand_name or not category_name or not sku:
                raise ValueError("product_name, brand, category, and sku are required.")
            if product_type not in valid_types:
                raise ValueError(
                    f"Invalid product_type '{product_type}'. "
                    f"Use one of: {', '.join(sorted(valid_types))}."
                )
            is_draft = sku.upper().startswith("AVN-DRAFT") or (
                (row.get("is_active") or "").strip().lower() in _FALSE_CELLS
            )
            put_on_sale = not is_draft and (
                (row.get("is_active") or "").strip().lower() in _TRUE_CELLS
            )
            order_values = _order_values(row)
            shipping_values = _variant_shipping_values(row)
            variant_picture = (row.get("variant_image_url") or "").strip()
            illustration_raw = (row.get("variant_image_is_illustration") or "").strip().lower()
            if illustration_raw not in _TRUE_CELLS | _FALSE_CELLS | {""}:
                raise ValueError(
                    "variant_image_is_illustration must be true or false "
                    f"(got {illustration_raw!r})."
                )
            is_illustration = illustration_raw in _TRUE_CELLS if illustration_raw else None
            existing = ProductVariant.objects.filter(sku=sku).first()
            if not price_raw and existing is not None:
                price_inr = existing.price_inr
                if put_on_sale and price_inr <= 0:
                    raise ValueError("price_inr is required before this can go on sale.")
            elif not price_raw and is_draft:
                price_inr = Decimal("0.00")
            else:
                price_inr = _parse_decimal_cell(price_raw, "price_inr")
                if price_inr <= 0:
                    raise ValueError("price_inr must be greater than zero.")
            mrp_inr = _parse_decimal_cell(mrp_raw, "mrp_inr") if mrp_raw else None
            if mrp_inr is not None and mrp_inr <= 0:
                raise ValueError("mrp_inr must be greater than zero.")
            gst_rate = _parse_decimal_cell(gst_raw or "18.00", "gst_rate")
            if gst_rate < 0 or gst_rate > 28:
                raise ValueError("gst_rate must be between 0 and 28.")
            warranty_months = int(warranty_raw) if warranty_raw else 12
            if warranty_months < 0:
                raise ValueError("warranty_months must be zero or greater.")
            is_featured = featured_raw in {"1", "true", "yes"}
            if not hsn_code and existing is None and not is_draft:
                raise ValueError("hsn_code is required for a new product; invoices show it.")
            if colour_hex and not re.fullmatch(r"#[0-9a-fA-F]{6}", colour_hex):
                raise ValueError(f"colour_hex must look like #1A2B3C (got {colour_hex!r}).")
            for column, text in texts.items():
                limit = getattr(Product._meta.get_field(column), "max_length", None)
                if limit and len(text) > limit:
                    raise ValueError(f"{column} is longer than {limit} characters.")

            with transaction.atomic():
                brand_key = brand_name.lower()
                brand = brand_cache.get(brand_key)
                if brand is None:
                    brand = Brand.objects.filter(name__iexact=brand_name).first()
                    if brand is None:
                        brand, _ = Brand.objects.get_or_create(
                            slug=slugify(brand_name),
                            defaults={"name": brand_name},
                        )
                    brand_cache[brand_key] = brand
                category = category_cache.get(category_name.lower())
                if category is None:
                    # By name first: a category can have a slug that does not follow its name.
                    category = (
                        Category.objects.filter(name__iexact=category_name).order_by("pk").first()
                        or Category.objects.filter(slug=category_name.lower()).first()
                        or Category.objects.get_or_create(
                            slug=slugify(category_name), defaults={"name": category_name}
                        )[0]
                    )
                    category_cache[category_name.lower()] = category
                prod_slug = (row.get("product_slug") or "").strip() or slugify(name)
                product, created = Product.objects.get_or_create(
                    slug=prod_slug,
                    defaults={
                        "name": name,
                        "product_type": product_type,
                        "brand": brand,
                        "category": category,
                        "image_url": image_url,
                        "warranty_months": warranty_months,
                        "is_featured": is_featured,
                        "is_active": not is_draft,
                        **texts,
                        **order_values,
                    },
                )
                if not created:
                    changed_fields: list[str] = []
                    if image_url and product.image_url != image_url:
                        product.image_url = image_url
                        changed_fields.append("image_url")
                    if warranty_raw and product.warranty_months != warranty_months:
                        product.warranty_months = warranty_months
                        changed_fields.append("warranty_months")
                    if featured_raw and product.is_featured != is_featured:
                        product.is_featured = is_featured
                        changed_fields.append("is_featured")
                    if put_on_sale:
                        order_values["is_active"] = True
                    for column, text in {**texts, **order_values}.items():
                        if text != "" and getattr(product, column) != text:
                            setattr(product, column, text)
                            changed_fields.append(column)
                    if changed_fields:
                        product.save(update_fields=changed_fields)
                values: dict[str, Any] = {
                    "product": product,
                    "title": variant_title,
                    "price_inr": price_inr,
                    "mrp_inr": mrp_inr,
                    "gst_rate": gst_rate,
                    "hsn_code": hsn_code,
                    "colour": (row.get("colour") or "").strip(),
                    "colour_hex": colour_hex,
                    "material": (row.get("material") or "").strip(),
                    "is_active": not is_draft,
                    **shipping_values,
                }
                if existing is not None:
                    given = {
                        "title": row.get("variant_title"),
                        "mrp_inr": mrp_raw,
                        "gst_rate": gst_raw,
                        "hsn_code": hsn_code,
                        "colour": values["colour"],
                        "colour_hex": colour_hex,
                        "material": values["material"],
                        # A price file must not put a switched-off SKU back on sale.
                        "is_active": is_draft or (row.get("is_active") or "").strip(),
                    }
                    for column, cell in given.items():
                        if not cell:
                            del values[column]
                variant, _ = ProductVariant.objects.update_or_create(sku=sku, defaults=values)
                if variant_picture:
                    _set_variant_picture(variant, variant_picture, is_illustration)
                update_product_search_vector(product.pk)
                created_count += 1
        except (ValueError, InvalidOperation, Exception) as exc:
            errors.append({"row": row_num, "error": str(exc)})

    record_audit_event(  # transaction-ok: rows commit one by one
        action="create",
        model_name="catalog.ProductCSVImport",
        actor=actor,
        new_values={"imported": created_count, "error_count": len(errors)},
    )
    return {"imported": created_count, "errors": errors}


def set_product_attribute(
    product: Product,
    code: str,
    name: str,
    value: Any,
    unit: str = "",
    data_type: str = AttributeDefinition.DATA_TYPE_TEXT,
) -> AttributeValue:
    definition = get_or_create_attribute_definition(
        code=code,
        name=name,
        product_type=product.product_type,
        unit=unit,
        data_type=data_type,
    )
    normalized_value = validate_attribute_value(definition, value)
    attr_val, _ = AttributeValue.objects.update_or_create(
        product=product,
        definition=definition,
        defaults={"value": normalized_value},
    )
    invalidate_compatibility_cache()
    return attr_val


def set_variant_attribute(
    variant: ProductVariant,
    code: str,
    value: Any,
    name: str = "",
    unit: str = "",
    data_type: str = AttributeDefinition.DATA_TYPE_TEXT,
) -> VariantAttributeValue:
    definition = get_or_create_attribute_definition(
        code=code,
        name=name,
        product_type=variant.product.product_type,
        unit=unit,
        data_type=data_type,
    )
    normalized_value = validate_attribute_value(definition, value)
    variant_val, _ = VariantAttributeValue.objects.update_or_create(
        variant=variant,
        attribute=definition,
        defaults={"value": normalized_value},
    )
    invalidate_compatibility_cache()
    return variant_val


ACTIVE_CATEGORIES_CACHE_KEY = "catalog:active_categories:v1"


def get_cached_active_categories() -> list[dict[str, Any]]:
    """Return active categories from Redis/cache, populating on cache miss."""
    cached = cache.get(ACTIVE_CATEGORIES_CACHE_KEY)
    if cached is not None:
        return list(cached)

    rows = list(
        Category.objects.filter(is_active=True)
        .select_related("parent")
        .values(
            "id",
            "name",
            "slug",
            "description",
            "parent_id",
            "is_active",
            "meta_title",
            "meta_description",
        )
    )
    data = [
        {
            "id": r["id"],
            "name": r["name"],
            "slug": r["slug"],
            "description": r["description"],
            "parent": r["parent_id"],
            "is_active": r["is_active"],
            "meta_title": r["meta_title"],
            "meta_description": r["meta_description"],
        }
        for r in rows
    ]
    cache.set(ACTIVE_CATEGORIES_CACHE_KEY, data, timeout=300)
    return data


def invalidate_catalog_cache() -> None:
    cache.delete(ACTIVE_CATEGORIES_CACHE_KEY)


def made_to_order_variant_ids(variant_ids: Iterable[int] | None = None) -> set[int]:
    """Variants of products that are printed after the order: they have no stock to run out of."""
    variants = ProductVariant.objects.filter(product__made_to_order=True)
    if variant_ids is not None:
        variants = variants.filter(pk__in=list(variant_ids))
    return set(variants.values_list("pk", flat=True))


def variants_for_sale_without_stock(*, or_low: bool = False) -> QuerySet[ProductVariant]:
    """Variants the shop shows as sold out because nobody entered their stock.

    A low-stock count cannot find them: it reads stock rows, and these have none. ``or_low``
    adds the variants at or below their reorder point.
    """
    from inventory.services import low_stock_variant_ids, stocked_variant_ids

    wanted = ~Q(pk__in=stocked_variant_ids())
    if or_low:
        wanted |= Q(pk__in=low_stock_variant_ids())
    return ProductVariant.objects.filter(
        wanted, is_active=True, product__is_active=True, product__made_to_order=False
    )
