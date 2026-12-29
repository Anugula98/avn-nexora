
from __future__ import annotations

from datetime import timedelta
from decimal import Decimal
from typing import Any

from django.conf import settings
from django.contrib.postgres.search import SearchVectorField
from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models, transaction
from django.db.models import Q
from django.utils import timezone

from catalog.validators import validate_menu_picture_url, validate_model_3d_url
from common import db_constraints as dbc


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


class Model3D(models.Model):
    """A 3D picture staff can give to a category. New ones need only a .glb file, not new code."""

    name = models.CharField(max_length=80, unique=True)
    built_in = models.CharField(
        "built-in drawing",
        max_length=20,
        blank=True,
        default="",
        editable=False,
        help_text="Name of a model drawn by the storefront (frontend/src/three/models.js).",
    )
    file_url = models.URLField(
        "3D file URL",
        max_length=500,
        blank=True,
        default="",
        validators=[validate_model_3d_url],
        help_text=(
            "A .glb file on Cloudinary (upload it as a raw file), best under 3 MB. "
            "On a built-in model, the file replaces the built-in drawing."
        ),
    )

    class Meta:
        ordering = ["name"]
        verbose_name = "3D model"

    def __str__(self) -> str:
        return self.name

    def clean(self) -> None:
        super().clean()
        if not self.built_in and not self.file_url:
            raise ValidationError({"file_url": "Add the address of the .glb file."})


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
    show_on_home = models.BooleanField(
        "show on home page",
        default=True,
        help_text="Gives the category its own card on the home page. The menu shows it either way.",
    )
    model_3d = models.ForeignKey(
        Model3D,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="categories",
        verbose_name="3D model",
        help_text="Shown on the home page card. Leave empty to show the category image.",
    )
    # db_default: the previous release can still add categories after a rollback.
    menu_image_url = models.URLField(
        "menu picture URL",
        max_length=500,
        blank=True,
        default="",
        db_default="",
        validators=[validate_menu_picture_url],
        help_text=(
            "Still picture on the category's card in the menu, best 440 x 396 with a transparent "
            "background. Without it, the card shows text only."
        ),
    )
    menu_turntable_url = models.URLField(
        "menu turntable URL",
        max_length=500,
        blank=True,
        default="",
        db_default="",
        validators=[validate_menu_picture_url],
        help_text=(
            "Optional. One wide picture (4840 x 396) of the same object from 11 angles, side by "
            "side, so that it turns to face the mouse. Without it, the menu picture stays still."
        ),
    )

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
    description_heading = models.CharField(
        max_length=90,
        blank=True,
        default="",
        db_default="",  # the previous release can still add products after a rollback
        help_text='Headline above the description, such as "Made for parts that bend". Optional.',
    )
    key_features = models.TextField(
        blank=True,
        default="",
        help_text="Key features in HTML or plain text format.",
    )
    image_url = models.URLField(max_length=500, blank=True, default="")
    thumbnail_url = models.URLField(max_length=500, blank=True, default="")
    datasheet_url = models.URLField(max_length=500, blank=True, default="")
    user_manual_url = models.URLField(max_length=500, blank=True, default="")
    video_url = models.URLField(max_length=500, blank=True, default="")
    model_3d_url = models.URLField(
        "3D model URL",
        max_length=500,
        blank=True,
        default="",
        validators=[validate_model_3d_url],
        help_text=(
            "Optional .glb file on Cloudinary (upload it as a raw file). "
            "Adds a 3D view to the product page."
        ),
    )
    highlights = models.JSONField(default=list, blank=True)
    warranty_months = models.PositiveIntegerField(default=12)
    lead_time_days = models.PositiveIntegerField(default=2)
    made_to_order = models.BooleanField(
        "printed to order",
        default=False,
        db_default=False,  # the version before this one adds products without it
        help_text=(
            "You print it after the order, so it never sells out and needs no stock. The shop "
            "shows the lead time instead."
        ),
    )
    personal_text_label = models.CharField(
        "text to ask for",
        max_length=80,
        blank=True,
        default="",
        db_default="",  # the version before this one adds products without it
        help_text=(
            "For a personalised product, such as “Name on the bookmark”. The customer must fill "
            "it in before the product goes into the cart, and you see it on the order. Leave it "
            "empty for no text box."
        ),
    )
    personal_text_max = models.PositiveSmallIntegerField(
        "longest text",
        default=40,
        db_default=40,
        validators=[MinValueValidator(1), MaxValueValidator(120)],
        help_text="How many characters fit, counting spaces. At most 120.",
    )
    min_order_quantity = models.PositiveIntegerField(default=1)
    weight_grams = models.PositiveIntegerField(null=True, blank=True)
    dimensions_cm = models.CharField(max_length=64, blank=True, default="")
    country_of_origin = models.CharField(
        max_length=60,
        blank=True,
        default="",
        db_default="",  # the version before this one adds products without it
        help_text="Where it was made, such as India. The product page shows it.",
    )
    made_by_us = models.BooleanField(
        "made by us",
        default=False,
        db_default=False,
        help_text=(
            "Ticked: the product page names the company and address of the seller record as the "
            "manufacturer, and follows it when it changes. Not ticked: it shows the text below."
        ),
    )
    manufacturer = models.CharField(
        max_length=300,
        blank=True,
        default="",
        db_default="",
        help_text="Name and full address of who made it. The product page shows it.",
    )
    packer_importer = models.CharField(
        "packer or importer",
        max_length=300,
        blank=True,
        default="",
        db_default="",
        help_text=(
            "Name and full address of who packed or imported it, when that is not the manufacturer."
        ),
    )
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
        constraints = [
            *dbc.percent("prod", "bundle_discount_percent"),
        ]

    def gallery(self) -> list[Any]:
        """Live pictures, the main one first and those of single variants last.

        Prefetch ``media_links__media_asset`` when reading several products.
        """
        links = [
            link
            for link in self.media_links.all()
            if link.is_active and link.media_asset.is_active
        ]
        return sorted(
            links,
            key=lambda link: (
                link.variant_id is not None, not link.is_primary, link.position, link.pk
            ),
        )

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
    weight_grams = models.PositiveIntegerField(
        null=True,
        blank=True,
        help_text="Packed weight, only if it differs from the product's, as for another size.",
    )
    dimensions_cm = models.CharField(
        max_length=64,
        blank=True,
        default="",
        db_default="",
        help_text="Package size, only if it differs from the product's.",
    )
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["price_inr", "sku"]
        constraints = [
            *dbc.non_negative("variant", "price_inr", "mrp_inr", "sale_price_inr"),
            *dbc.percent("variant", "gst_rate"),
            dbc.lte("variant", "sale_price_inr", "price_inr"),
            dbc.lte("variant", "price_inr", "mrp_inr"),
        ]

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

    @property
    def shipping_weight_grams(self) -> int | None:
        """Its own packed weight, else the product's."""
        return self.weight_grams or self.product.weight_grams

    def picture_url(self) -> str:
        """A small picture of this variant, else the product's main one. Empty without a picture.

        Prefetch ``product__media_links__media_asset`` when reading several variants.
        """
        links = self.product.gallery()
        own = [link for link in links if link.variant_id == self.pk]
        shared = [link for link in links if link.variant_id is None]
        if not (own or shared):
            return ""
        picture = (own or shared)[0]
        return str(picture.thumb_url or picture.image_url)

    def save(self, *args: Any, **kwargs: Any) -> None:
        """Every price change passes here, so that the shop can show what it cost before."""
        with transaction.atomic():
            super().save(*args, **kwargs)
            fields = kwargs.get("update_fields")
            if fields is None or "price_inr" in fields:
                price = Decimal(str(self.price_inr)).quantize(Decimal("0.01"))
                last = VariantPrice.objects.filter(variant_id=self.pk).first()
                if last is None or last.price_inr != price:
                    VariantPrice.objects.create(variant_id=self.pk, price_inr=price)

    @property
    def prior_price_inr(self) -> Decimal | None:
        """The lowest price in the 30 days before the present price began; None without one.

        E-Commerce Rules 2020, rule 4(13), from 1 January 2027: a price reduction is shown with
        this price. Prefetch ``selling_prices`` when reading several variants.
        """
        history = list(self.selling_prices.all())  # newest first
        if not history:
            return None
        start = history[0].since - PRIOR_PRICE_DAYS
        lowest, until = None, history[0].since
        for row in history[1:]:
            if until <= start:
                break
            lowest = row.price_inr if lowest is None else min(lowest, row.price_inr)
            until = row.since
        return lowest

    def __str__(self) -> str:
        return f"{self.sku} ({self.title})"


PRIOR_PRICE_DAYS = timedelta(days=30)


class VariantPrice(models.Model):
    """A selling price and since when it applies; it ends where the next row begins."""

    variant = models.ForeignKey(
        ProductVariant, on_delete=models.CASCADE, related_name="selling_prices"
    )
    price_inr = models.DecimalField("price", max_digits=12, decimal_places=2)
    since = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["-since", "-id"]
        verbose_name = "earlier price"
        verbose_name_plural = "earlier prices"
        indexes = [models.Index(fields=["variant", "-since"], name="variant_price_since_idx")]
        constraints = [*dbc.non_negative("variantprice", "price_inr")]

    def __str__(self) -> str:
        return f"{self.variant}: {self.price_inr}"


class ProductKeyFact(models.Model):
    """One short fact with an icon, in the row under the product's pictures."""

    class Icon(models.TextChoices):
        CHECK = "check", "Tick"
        FLEX = "flex", "Waves (flexible)"
        SHIELD = "shield", "Shield (tough, safe)"
        GRIP = "grip", "Hexagon (grip, structure)"
        FLAT = "flat", "Flat on the plate (no warping)"
        HEAT = "heat", "Thermometer (heat)"
        SPEED = "speed", "Gauge (speed)"
        SIZE = "size", "Ruler (size, accuracy)"
        FINISH = "finish", "Sparkles (surface, finish)"
        WEIGHT = "weight", "Weight"
        POWER = "power", "Plug (power)"

    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name="key_facts")
    icon = models.CharField(max_length=12, choices=Icon.choices, default=Icon.CHECK)
    title = models.CharField(max_length=40)
    note = models.CharField(max_length=80, blank=True, default="")
    position = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["position", "id"]

    def __str__(self) -> str:
        return self.title


class ProductFitNote(models.Model):
    """One line of "Will it work on your printer?" on the product page."""

    class Kind(models.TextChoices):
        WORKS = "works", "Works (green tick)"
        WARNING = "warning", "Take care (amber warning)"

    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name="printer_fit")
    kind = models.CharField(max_length=8, choices=Kind.choices, default=Kind.WORKS)
    title = models.CharField(max_length=80)
    note = models.CharField(max_length=200, blank=True, default="")
    position = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["position", "id"]

    def __str__(self) -> str:
        return self.title


class StockAlert(models.Model):
    """A visitor's request for one email when a variant is back in stock."""

    variant = models.ForeignKey(
        ProductVariant, on_delete=models.CASCADE, related_name="stock_alerts"
    )
    email = models.EmailField()
    created_at = models.DateTimeField(auto_now_add=True)
    notified_at = models.DateTimeField(null=True, blank=True, db_index=True)

    class Meta:
        ordering = ["-created_at", "-id"]
        constraints = [
            models.UniqueConstraint(
                fields=["variant", "email"],
                condition=Q(notified_at__isnull=True),
                name="uniq_open_stock_alert",
            )
        ]

    def __str__(self) -> str:
        return f"{self.email}: {self.variant.sku}"


class AttributeGroup(models.Model):
    code = models.SlugField(max_length=64, unique=True)
    name = models.CharField(max_length=120, unique=True)
    description = models.TextField(blank=True, default="")
    position = models.PositiveIntegerField(default=0, db_index=True)
    is_active = models.BooleanField(default=True, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["position", "name"]

    def __str__(self) -> str:
        return f"{self.code} - {self.name}"


class AttributeDefinition(models.Model):
    DATA_TYPE_TEXT = "text"
    DATA_TYPE_INTEGER = "integer"
    DATA_TYPE_DECIMAL = "decimal"
    DATA_TYPE_BOOLEAN = "boolean"
    DATA_TYPE_SINGLE_SELECT = "single_select"
    DATA_TYPE_MULTI_SELECT = "multi_select"
    DATA_TYPE_RANGE = "range"
    DATA_TYPE_JSON = "json"
    DATA_TYPE_URL = "url"

    DATA_TYPES = [
        (DATA_TYPE_TEXT, "Text"),
        (DATA_TYPE_INTEGER, "Integer"),
        (DATA_TYPE_DECIMAL, "Decimal"),
        (DATA_TYPE_BOOLEAN, "Boolean"),
        (DATA_TYPE_SINGLE_SELECT, "Single Select"),
        (DATA_TYPE_MULTI_SELECT, "Multiple Select"),
        (DATA_TYPE_RANGE, "Range"),
        (DATA_TYPE_JSON, "JSON"),
        (DATA_TYPE_URL, "URL"),
    ]

    product_type = models.CharField(
        max_length=20,
        choices=Product.PRODUCT_TYPES,
        blank=True,
        default="",
        db_index=True,
    )
    code = models.SlugField(max_length=64)
    name = models.CharField(max_length=100)
    group = models.ForeignKey(
        AttributeGroup,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="attributes",
    )
    description = models.TextField(blank=True, default="")
    data_type = models.CharField(
        max_length=20,
        choices=DATA_TYPES,
        default=DATA_TYPE_TEXT,
        db_index=True,
    )
    unit = models.CharField(max_length=24, blank=True, default="")
    default_value = models.TextField(blank=True, default="")
    validation_rules = models.JSONField(default=dict, blank=True)
    is_filterable = models.BooleanField(default=False, db_index=True)
    is_searchable = models.BooleanField(default=False, db_index=True)
    is_comparable = models.BooleanField(default=True, db_index=True)
    is_variant_attribute = models.BooleanField(default=False, db_index=True)
    is_visible = models.BooleanField(default=True, db_index=True)
    is_active = models.BooleanField(default=True, db_index=True)
    position = models.PositiveIntegerField(default=0, db_index=True)
    sort_order = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(default=timezone.now, editable=False)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["position", "sort_order", "name"]
        unique_together = [("product_type", "code")]

    def __str__(self) -> str:
        label = f"{self.code} - {self.name}"
        return f"{self.product_type}: {label}" if self.product_type else label


class AttributeOption(models.Model):
    attribute = models.ForeignKey(
        AttributeDefinition,
        on_delete=models.CASCADE,
        related_name="options",
    )
    code = models.SlugField(max_length=64)
    label = models.CharField(max_length=120)
    value = models.CharField(max_length=120)
    colour_hex = models.CharField(max_length=7, blank=True, default="")
    position = models.PositiveIntegerField(default=0, db_index=True)
    is_active = models.BooleanField(default=True, db_index=True)

    class Meta:
        ordering = ["position", "label"]
        unique_together = [("attribute", "code")]

    def __str__(self) -> str:
        return f"{self.attribute.code}: {self.label}"


class ProductTypeAttribute(models.Model):
    product_type = models.CharField(
        max_length=20,
        choices=Product.PRODUCT_TYPES,
        db_index=True,
    )
    attribute = models.ForeignKey(
        AttributeDefinition,
        on_delete=models.CASCADE,
        related_name="product_type_mappings",
    )
    is_required = models.BooleanField(default=False, db_index=True)
    position = models.PositiveIntegerField(default=0, db_index=True)
    is_active = models.BooleanField(default=True, db_index=True)

    class Meta:
        ordering = ["product_type", "position", "attribute__position", "attribute__name"]
        unique_together = [("product_type", "attribute")]

    def __str__(self) -> str:
        return f"{self.product_type} -> {self.attribute.code}"


class AttributeValue(models.Model):
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name="attributes")
    definition = models.ForeignKey(
        AttributeDefinition,
        on_delete=models.CASCADE,
        related_name="values",
    )
    value = models.TextField()
    created_at = models.DateTimeField(default=timezone.now, editable=False)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        unique_together = [("product", "definition")]
        ordering = ["definition__position", "definition__sort_order", "definition__name"]

    @property
    def attribute(self) -> AttributeDefinition:
        return self.definition

    def __str__(self) -> str:
        return f"{self.product.slug} - {self.definition.name}: {self.value}"


class VariantAttributeValue(models.Model):
    variant = models.ForeignKey(
        ProductVariant,
        on_delete=models.CASCADE,
        related_name="attribute_values",
    )
    attribute = models.ForeignKey(
        AttributeDefinition,
        on_delete=models.CASCADE,
        related_name="variant_values",
    )
    value = models.TextField()
    created_at = models.DateTimeField(default=timezone.now, editable=False)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        unique_together = [("variant", "attribute")]
        ordering = ["attribute__position", "attribute__sort_order", "attribute__name"]

    def __str__(self) -> str:
        return f"{self.variant.sku} - {self.attribute.name}: {self.value}"


class CompatibilityType(models.Model):
    CODE_COMPATIBLE_WITH = "compatible_with"
    CODE_REQUIRES = "requires"
    CODE_REPLACEMENT_FOR = "replacement_for"
    CODE_UPGRADE_FOR = "upgrade_for"
    CODE_ACCESSORY_FOR = "accessory_for"
    CODE_MATERIAL_FOR = "material_for"
    CODE_OPTIONAL_FOR = "optional_for"
    CODE_NOT_COMPATIBLE_WITH = "not_compatible_with"

    code = models.SlugField(max_length=64, unique=True)
    name = models.CharField(max_length=120, unique=True)
    description = models.TextField(blank=True, default="")
    is_symmetric = models.BooleanField(default=False, db_index=True)
    is_active = models.BooleanField(default=True, db_index=True)
    created_at = models.DateTimeField(default=timezone.now, editable=False)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "compatibility_types"
        ordering = ["name"]

    def __str__(self) -> str:
        return f"{self.code} - {self.name}"


class VerificationStatusChoices(models.TextChoices):
    PENDING = "pending", "Pending Verification"
    VERIFIED = "verified", "Verified"
    REJECTED = "rejected", "Rejected"
    EXPIRED = "expired", "Expired"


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
    compatibility_type = models.ForeignKey(
        CompatibilityType,
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="product_compatibilities",
    )
    notes = models.CharField(max_length=255, blank=True, default="")
    verification_status = models.CharField(
        max_length=20,
        choices=VerificationStatusChoices.choices,
        default=VerificationStatusChoices.PENDING,
        db_index=True,
    )
    verification_source = models.CharField(max_length=160, blank=True, default="")
    verified_at = models.DateTimeField(null=True, blank=True)
    verified_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="verified_product_compatibilities",
    )
    is_active = models.BooleanField(default=True, db_index=True)
    created_at = models.DateTimeField(default=timezone.now, editable=False)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "product_compatibilities"
        unique_together = [("source_product", "target_product", "compatibility_type")]
        indexes = [
            models.Index(
                fields=["source_product", "verification_status", "is_active"],
                name="prod_compat_src_stat_idx",
            ),
            models.Index(
                fields=["target_product", "verification_status", "is_active"],
                name="prod_compat_tgt_stat_idx",
            ),
        ]

    def clean(self) -> None:
        if self.source_product_id and self.source_product_id == self.target_product_id:
            raise ValidationError("A product cannot have a compatibility relation with itself.")

    def save(self, *args: object, **kwargs: object) -> None:
        self.full_clean()
        super().save(*args, **kwargs)  # type: ignore[arg-type]

    def __str__(self) -> str:
        rel = self.compatibility_type.code if self.compatibility_type else "compatible_with"
        return f"{self.source_product.slug} [{rel}] {self.target_product.slug}"


class VariantCompatibility(models.Model):
    source_variant = models.ForeignKey(
        ProductVariant,
        on_delete=models.CASCADE,
        related_name="compatible_variants",
    )
    target_variant = models.ForeignKey(
        ProductVariant,
        on_delete=models.CASCADE,
        related_name="compatible_variant_sources",
    )
    compatibility_type = models.ForeignKey(
        CompatibilityType,
        on_delete=models.PROTECT,
        related_name="variant_compatibilities",
    )
    notes = models.CharField(max_length=255, blank=True, default="")
    verification_status = models.CharField(
        max_length=20,
        choices=VerificationStatusChoices.choices,
        default=VerificationStatusChoices.PENDING,
        db_index=True,
    )
    verification_source = models.CharField(max_length=160, blank=True, default="")
    verified_at = models.DateTimeField(null=True, blank=True)
    verified_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="verified_variant_compatibilities",
    )
    is_active = models.BooleanField(default=True, db_index=True)
    created_at = models.DateTimeField(default=timezone.now, editable=False)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "variant_compatibilities"
        unique_together = [("source_variant", "target_variant", "compatibility_type")]
        indexes = [
            models.Index(
                fields=["source_variant", "verification_status", "is_active"],
                name="var_compat_src_stat_idx",
            ),
            models.Index(
                fields=["target_variant", "verification_status", "is_active"],
                name="var_compat_tgt_stat_idx",
            ),
        ]

    def clean(self) -> None:
        if self.source_variant_id and self.source_variant_id == self.target_variant_id:
            raise ValidationError("A variant cannot have a compatibility relation with itself.")

    def save(self, *args: object, **kwargs: object) -> None:
        self.full_clean()
        super().save(*args, **kwargs)  # type: ignore[arg-type]

    def __str__(self) -> str:
        code = self.compatibility_type.code
        return f"{self.source_variant.sku} [{code}] {self.target_variant.sku}"


class CompatibilityRule(models.Model):
    code = models.SlugField(max_length=64, unique=True)
    name = models.CharField(max_length=120)
    description = models.TextField(blank=True, default="")
    source_product_type = models.CharField(
        max_length=20, choices=Product.PRODUCT_TYPES, db_index=True
    )
    target_product_type = models.CharField(
        max_length=20, choices=Product.PRODUCT_TYPES, db_index=True
    )
    compatibility_type = models.ForeignKey(
        CompatibilityType,
        on_delete=models.PROTECT,
        related_name="rules",
    )
    conditions = models.JSONField(default=dict)
    priority = models.PositiveIntegerField(default=100, db_index=True)
    is_active = models.BooleanField(default=True, db_index=True)
    created_at = models.DateTimeField(default=timezone.now, editable=False)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "compatibility_rules"
        ordering = ["priority", "code"]
        indexes = [
            models.Index(
                fields=["source_product_type", "target_product_type", "is_active", "priority"],
                name="compat_rule_types_prio_idx",
            ),
        ]

    def __str__(self) -> str:
        types = f"{self.source_product_type} -> {self.target_product_type}"
        return f"{self.code} - {self.name} ({types})"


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
