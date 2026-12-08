from __future__ import annotations

from decimal import Decimal

from django.contrib.postgres.search import SearchVectorField
from django.core.exceptions import ValidationError
from django.db import models
from django.utils import timezone


class Brand(models.Model):
    name = models.CharField(max_length=120, unique=True)
    slug = models.SlugField(max_length=140, unique=True)
    logo_url = models.URLField(max_length=500, blank=True, default="")
    description = models.TextField(blank=True, default="")
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["name"]

    def __str__(self) -> str:
        return self.name


class Category(models.Model):
    name = models.CharField(max_length=120)
    slug = models.SlugField(max_length=140, unique=True)
    image_url = models.URLField(max_length=500, blank=True, default="")
    position = models.PositiveIntegerField(default=0, db_index=True)
    parent = models.ForeignKey(
        "self",
        null=True,
        blank=True,
        on_delete=models.CASCADE,
        related_name="children",
    )
    description = models.TextField(blank=True, default="")
    meta_title = models.CharField(max_length=160, blank=True, default="")
    meta_description = models.CharField(max_length=320, blank=True, default="")
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["position", "name"]
        verbose_name_plural = "categories"

    def __str__(self) -> str:
        return self.name


class Product(models.Model):
    TYPE_PRINTER = "printer"
    TYPE_SCANNER = "scanner"
    TYPE_FILAMENT = "filament"
    TYPE_RESIN = "resin"
    TYPE_ACCESSORY = "accessory"
    TYPE_SPARE_PART = "spare_part"
    TYPE_PRINTED_PRODUCT = "printed_product"
    TYPE_SERVICE = "service"

    PRODUCT_TYPES = [
        (TYPE_PRINTER, "3D Printer"),
        (TYPE_SCANNER, "3D Scanner"),
        (TYPE_FILAMENT, "Filament"),
        (TYPE_RESIN, "Resin"),
        (TYPE_ACCESSORY, "Accessory"),
        (TYPE_SPARE_PART, "Spare Part"),
        (TYPE_PRINTED_PRODUCT, "Printed Product"),
        (TYPE_SERVICE, "Service"),
    ]

    name = models.CharField(max_length=200)
    slug = models.SlugField(max_length=220, unique=True)
    product_type = models.CharField(max_length=20, choices=PRODUCT_TYPES, db_index=True)
    brand = models.ForeignKey(Brand, on_delete=models.PROTECT, related_name="products")
    category = models.ForeignKey(Category, on_delete=models.PROTECT, related_name="products")
    short_description = models.CharField(max_length=320, blank=True, default="")
    description = models.TextField(blank=True, default="")
    image_url = models.URLField(max_length=500, blank=True, default="")
    thumbnail_url = models.URLField(max_length=500, blank=True, default="")
    datasheet_url = models.URLField(max_length=500, blank=True, default="")
    user_manual_url = models.URLField(max_length=500, blank=True, default="")
    video_url = models.URLField(max_length=500, blank=True, default="")
    highlights = models.JSONField(default=list, blank=True)
    warranty_months = models.PositiveIntegerField(default=12)
    lead_time_days = models.PositiveIntegerField(default=2)
    min_order_quantity = models.PositiveIntegerField(default=1)
    weight_grams = models.PositiveIntegerField(null=True, blank=True)
    dimensions_cm = models.CharField(max_length=64, blank=True, default="")
    is_featured = models.BooleanField(default=False, db_index=True)
    is_active = models.BooleanField(default=True, db_index=True)
    is_demo = models.BooleanField(default=False)
    is_bundle = models.BooleanField(default=False)
    bundle_discount_percent = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        default=Decimal("0.00"),
    )
    meta_title = models.CharField(max_length=160, blank=True, default="")
    meta_description = models.CharField(max_length=320, blank=True, default="")
    search_vector = SearchVectorField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at", "name"]
        indexes = [
            models.Index(
                fields=["is_active", "product_type", "-created_at"],
                name="cat_prod_active_type_idx",
            ),
            models.Index(
                fields=["category", "is_active"],
                name="cat_prod_cat_active_idx",
            ),
        ]

    def __str__(self) -> str:
        return self.name


class ProductVariant(models.Model):
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name="variants")
    sku = models.CharField(max_length=64, unique=True, db_index=True)
    title = models.CharField(max_length=150)
    price_inr = models.DecimalField(max_digits=12, decimal_places=2)
    mrp_inr = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    sale_price_inr = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    sale_starts_at = models.DateTimeField(null=True, blank=True)
    sale_ends_at = models.DateTimeField(null=True, blank=True)
    gst_rate = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal("18.00"))
    hsn_code = models.CharField(max_length=16, default="8477")
    colour = models.CharField(max_length=64, blank=True, default="", db_index=True)
    colour_hex = models.CharField(max_length=7, blank=True, default="")
    material = models.CharField(max_length=64, blank=True, default="", db_index=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["price_inr", "sku"]

    def clean(self) -> None:
        super().clean()
        if (
            self.mrp_inr is not None
            and self.price_inr is not None
            and self.mrp_inr < self.price_inr
        ):
            raise ValidationError(
                {"mrp_inr": "MRP must be greater than or equal to selling price."}
            )
        if self.sale_price_inr is not None:
            if self.sale_price_inr <= 0:
                raise ValidationError({"sale_price_inr": "Sale price must be greater than zero."})
            if self.price_inr is not None and self.sale_price_inr >= self.price_inr:
                raise ValidationError(
                    {"sale_price_inr": "Sale price must be less than regular selling price."}
                )
        if self.sale_starts_at and self.sale_ends_at and self.sale_ends_at < self.sale_starts_at:
            raise ValidationError(
                {"sale_ends_at": "Sale end time must be after sale start time."}
            )

    @property
    def effective_price_inr(self) -> Decimal:
        """Return active flash sale price if currently within window, else regular price."""
        if self.sale_price_inr is None:
            return self.price_inr
        now = timezone.now()
        if self.sale_starts_at and now < self.sale_starts_at:
            return self.price_inr
        if self.sale_ends_at and now > self.sale_ends_at:
            return self.price_inr
        return self.sale_price_inr

    def __str__(self) -> str:
        return f"{self.sku} ({self.title})"


class ProductMedia(models.Model):
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name="media")
    variant = models.ForeignKey(
        ProductVariant,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="media",
    )
    image_url = models.CharField(max_length=500)
    thumb_url = models.CharField(max_length=500, blank=True, default="")
    medium_url = models.CharField(max_length=500, blank=True, default="")
    alt_text = models.CharField(max_length=255, blank=True, default="")
    sort_order = models.PositiveIntegerField(default=0)
    is_primary = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-is_primary", "sort_order", "id"]

    def __str__(self) -> str:
        return f"Media for {self.product.slug}"


class AttributeDefinition(models.Model):
    product_type = models.CharField(max_length=20, choices=Product.PRODUCT_TYPES, db_index=True)
    code = models.SlugField(max_length=64)
    name = models.CharField(max_length=100)
    unit = models.CharField(max_length=24, blank=True, default="")
    sort_order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["product_type", "sort_order", "name"]
        unique_together = [("product_type", "code")]

    def __str__(self) -> str:
        return f"{self.product_type}:{self.name}"


class AttributeValue(models.Model):
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name="attributes")
    definition = models.ForeignKey(
        AttributeDefinition,
        on_delete=models.CASCADE,
        related_name="values",
    )
    value = models.CharField(max_length=255)

    class Meta:
        unique_together = [("product", "definition")]
        ordering = ["definition__sort_order", "definition__name"]

    def __str__(self) -> str:
        return f"{self.product.slug} - {self.definition.name}: {self.value}"


class ProductCompatibility(models.Model):
    source_product = models.ForeignKey(
        Product,
        on_delete=models.CASCADE,
        related_name="compatible_with",
    )
    target_product = models.ForeignKey(
        Product,
        on_delete=models.CASCADE,
        related_name="compatible_sources",
    )
    notes = models.CharField(max_length=255, blank=True, default="")

    class Meta:
        unique_together = [("source_product", "target_product")]


class BundleItem(models.Model):
    bundle_product = models.ForeignKey(
        Product,
        on_delete=models.CASCADE,
        related_name="bundle_items",
    )
    variant = models.ForeignKey(
        ProductVariant,
        on_delete=models.CASCADE,
        related_name="in_bundles",
    )
    quantity = models.PositiveIntegerField(default=1)

    class Meta:
        unique_together = [("bundle_product", "variant")]
