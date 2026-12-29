from __future__ import annotations

from typing import Any

from drf_spectacular.utils import extend_schema_field
from rest_framework import serializers

from catalog.attribute_services import (
    group_resolved_attributes,
    resolve_loaded_attributes,
    resolve_product_attributes,
    type_attributes,
    validate_attribute_value,
)
from catalog.compatibility_services import validate_rule_conditions
from catalog.models import (
    AttributeDefinition,
    AttributeGroup,
    AttributeOption,
    AttributeValue,
    Brand,
    Category,
    CompatibilityRule,
    CompatibilityType,
    Product,
    ProductCompatibility,
    ProductFitNote,
    ProductKeyFact,
    ProductTypeAttribute,
    ProductVariant,
    VariantAttributeValue,
    VariantCompatibility,
)

# --- Schema-only serializers -------------------------------------------------------------
# Describe the dicts returned by SerializerMethodFields so the OpenAPI schema (and the typed
# frontend client generated from it) knows their shape. Never used to (de)serialize data.
from checkout.sellers import (
    charges_gst,
    current_seller,
    hide_legal_name,
    maker_text,
    sales_gst_rate,
)
from integrations.shipping import delivery_estimate
from media_master.models import MediaLink


class ResolvedAttributeSchemaSerializer(serializers.Serializer):
    code = serializers.CharField()
    name = serializers.CharField()
    value = serializers.CharField(help_text="Stored and returned as text for every data_type")
    unit = serializers.CharField(allow_blank=True)
    data_type = serializers.CharField()
    group_code = serializers.CharField()
    group_name = serializers.CharField()
    group_position = serializers.IntegerField()
    position = serializers.IntegerField(allow_null=True)
    is_required = serializers.BooleanField()
    is_filterable = serializers.BooleanField()
    is_searchable = serializers.BooleanField()
    is_comparable = serializers.BooleanField()
    is_variant_attribute = serializers.BooleanField()
    is_visible = serializers.BooleanField()
    scale_min = serializers.FloatField(
        allow_null=True, help_text="Lowest value of the scale, from the attribute's rules"
    )
    scale_max = serializers.FloatField(allow_null=True)
    # The payload key is "source", which shadows Field.source for mypy only: DRF's metaclass
    # moves declared fields off the class, so the serializer's own .source is unaffected.
    source = serializers.CharField()  # type: ignore[assignment]


class SpecificationGroupSchemaSerializer(serializers.Serializer):
    code = serializers.CharField()
    name = serializers.CharField()
    position = serializers.IntegerField()
    attributes = ResolvedAttributeSchemaSerializer(many=True)


STOCK_STATUS_FIELD = serializers.ChoiceField(choices=["in_stock", "out_of_stock"])


class BrandSerializer(serializers.ModelSerializer):
    class Meta:
        model = Brand
        fields = ["id", "name", "slug", "logo_url", "description", "is_active"]


class CategorySerializer(serializers.ModelSerializer):
    parent_slug = serializers.CharField(source="parent.slug", read_only=True, default="")

    class Meta:
        model = Category
        fields = [
            "id",
            "name",
            "slug",
            "image_url",
            "position",
            "parent",
            "parent_slug",
            "description",
            "meta_title",
            "meta_description",
            "is_active",
        ]


def _attributes(
    context: dict[str, Any], product: Product, variant: ProductVariant | None = None
) -> list[dict[str, Any]]:
    """On the public product page: from the values the view has loaded, not once per colour."""
    if not context.get("include_variant_attributes"):
        return resolve_product_attributes(product, variant)
    mappings = context.setdefault("type_attributes", {})
    if product.product_type not in mappings:
        mappings[product.product_type] = type_attributes(product.product_type)
    return resolve_loaded_attributes(product, variant, mappings[product.product_type])


class ProductVariantSerializer(serializers.ModelSerializer):
    stock_status = serializers.SerializerMethodField()
    low_stock_count = serializers.SerializerMethodField()
    resolved_attributes = serializers.SerializerMethodField()
    prior_price_inr = serializers.DecimalField(
        max_digits=12, decimal_places=2, read_only=True, allow_null=True
    )

    class Meta:
        model = ProductVariant
        fields = [
            "id",
            "sku",
            "title",
            "price_inr",
            "mrp_inr",
            "sale_price_inr",
            "sale_starts_at",
            "sale_ends_at",
            "effective_price_inr",
            "prior_price_inr",
            "gst_rate",
            "hsn_code",
            "colour",
            "colour_hex",
            "material",
            "weight_grams",
            "dimensions_cm",
            "is_active",
            "stock_status",
            "low_stock_count",
            "resolved_attributes",
        ]

    def to_representation(self, instance: ProductVariant) -> dict[str, Any]:
        data = super().to_representation(instance)
        if "charges_gst" not in self.context:  # once for a whole list
            self.context["charges_gst"] = charges_gst()
        data["gst_rate"] = str(sales_gst_rate(instance.gst_rate, gst=self.context["charges_gst"]))
        return data

    @extend_schema_field(ResolvedAttributeSchemaSerializer(many=True))
    def get_resolved_attributes(self, obj: ProductVariant) -> list[dict[str, Any]]:
        if not self.context.get("include_variant_attributes"):
            return []
        return _attributes(self.context, obj.product, obj)

    @extend_schema_field(STOCK_STATUS_FIELD)
    def get_stock_status(self, obj: ProductVariant) -> str:
        stock_map: dict[int, dict[str, Any]] = self.context.get("stock_map", {})
        info = stock_map.get(obj.pk)
        if not info:
            return "out_of_stock"
        return str(info.get("status", "out_of_stock"))

    def get_low_stock_count(self, obj: ProductVariant) -> int | None:
        stock_map: dict[int, dict[str, Any]] = self.context.get("stock_map", {})
        info = stock_map.get(obj.pk)
        if not info:
            return None
        val = info.get("low_stock_count")
        return int(val) if val is not None else None


class ProductMediaSerializer(serializers.ModelSerializer):
    image_url = serializers.CharField(max_length=500)
    thumb_url = serializers.CharField(read_only=True)
    medium_url = serializers.CharField(read_only=True)
    is_primary = serializers.SerializerMethodField()
    is_illustration = serializers.BooleanField(read_only=True)
    role = serializers.CharField(source="media_role", read_only=True)

    class Meta:
        model = MediaLink
        fields = [
            "id",
            "variant_id",
            "image_url",
            "thumb_url",
            "medium_url",
            "alt_text",
            "is_primary",
            "is_illustration",
            "role",
        ]

    def get_is_primary(self, obj: MediaLink) -> bool:
        """The product's main picture, not the main picture of one variant."""
        return obj.is_primary and obj.variant_id is None


class ProductKeyFactSerializer(serializers.ModelSerializer):
    class Meta:
        model = ProductKeyFact
        fields = ["icon", "title", "note"]


class ProductFitNoteSerializer(serializers.ModelSerializer):
    class Meta:
        model = ProductFitNote
        fields = ["kind", "title", "note"]


class StockAlertSerializer(serializers.Serializer):
    variant_id = serializers.IntegerField(min_value=1)
    email = serializers.EmailField(max_length=254)


class AttributeGroupSerializer(serializers.ModelSerializer):
    class Meta:
        model = AttributeGroup
        fields = [
            "id",
            "code",
            "name",
            "description",
            "position",
            "is_active",
            "created_at",
            "updated_at",
        ]


class AttributeOptionSerializer(serializers.ModelSerializer):
    class Meta:
        model = AttributeOption
        fields = [
            "id",
            "attribute",
            "code",
            "label",
            "value",
            "colour_hex",
            "position",
            "is_active",
        ]


class AttributeDefinitionSerializer(serializers.ModelSerializer):
    group_code = serializers.CharField(source="group.code", read_only=True, default="")
    group_name = serializers.CharField(source="group.name", read_only=True, default="")
    options = AttributeOptionSerializer(many=True, read_only=True)

    class Meta:
        model = AttributeDefinition
        fields = [
            "id",
            "product_type",
            "code",
            "name",
            "group",
            "group_code",
            "group_name",
            "description",
            "data_type",
            "unit",
            "default_value",
            "validation_rules",
            "is_filterable",
            "is_searchable",
            "is_comparable",
            "is_variant_attribute",
            "is_visible",
            "is_active",
            "position",
            "sort_order",
            "options",
        ]


class ProductTypeAttributeSerializer(serializers.ModelSerializer):
    attribute_code = serializers.CharField(source="attribute.code", read_only=True)
    attribute_name = serializers.CharField(source="attribute.name", read_only=True)
    data_type = serializers.CharField(source="attribute.data_type", read_only=True)
    unit = serializers.CharField(source="attribute.unit", read_only=True)

    class Meta:
        model = ProductTypeAttribute
        fields = [
            "id",
            "product_type",
            "attribute",
            "attribute_code",
            "attribute_name",
            "data_type",
            "unit",
            "is_required",
            "position",
            "is_active",
        ]


class VariantAttributeValueSerializer(serializers.ModelSerializer):
    code = serializers.CharField(source="attribute.code", read_only=True)
    name = serializers.CharField(source="attribute.name", read_only=True)
    unit = serializers.CharField(source="attribute.unit", read_only=True)

    class Meta:
        model = VariantAttributeValue
        fields = ["id", "variant", "attribute", "code", "name", "unit", "value"]

    def validate(self, attrs: dict[str, Any]) -> dict[str, Any]:
        attribute = attrs.get("attribute") or getattr(self.instance, "attribute", None)
        raw_val = attrs.get("value")
        if attribute is not None and raw_val is not None:
            attrs["value"] = validate_attribute_value(attribute, raw_val)
        return attrs


class AttributeValueSerializer(serializers.ModelSerializer):
    code = serializers.CharField(source="definition.code", read_only=True)
    name = serializers.CharField(source="definition.name", read_only=True)
    unit = serializers.CharField(source="definition.unit", read_only=True)
    data_type = serializers.CharField(source="definition.data_type", read_only=True)
    group_code = serializers.CharField(
        source="definition.group.code", read_only=True, default=""
    )
    group_name = serializers.CharField(
        source="definition.group.name", read_only=True, default=""
    )

    class Meta:
        model = AttributeValue
        fields = ["id", "code", "name", "unit", "data_type", "group_code", "group_name", "value"]


class CompatibilityTypeSerializer(serializers.ModelSerializer):
    class Meta:
        model = CompatibilityType
        fields = [
            "id",
            "code",
            "name",
            "description",
            "is_symmetric",
            "is_active",
            "created_at",
            "updated_at",
        ]


class CompatibilitySerializer(serializers.ModelSerializer):
    target_id = serializers.IntegerField(source="target_product.id", read_only=True)
    target_name = serializers.CharField(source="target_product.name", read_only=True)
    target_slug = serializers.CharField(source="target_product.slug", read_only=True)
    target_product_type = serializers.CharField(
        source="target_product.product_type", read_only=True
    )
    compatibility_type_code = serializers.CharField(
        source="compatibility_type.code", read_only=True, default="compatible_with"
    )

    class Meta:
        model = ProductCompatibility
        fields = [
            "target_id",
            "target_name",
            "target_slug",
            "target_product_type",
            "compatibility_type_code",
            "verification_status",
            "verification_source",
            "is_active",
            "notes",
        ]


class ProductCompatibilitySerializer(serializers.ModelSerializer):
    source_slug = serializers.CharField(source="source_product.slug", read_only=True)
    target_slug = serializers.CharField(source="target_product.slug", read_only=True)
    compatibility_type_code = serializers.CharField(
        source="compatibility_type.code", read_only=True, default=""
    )

    class Meta:
        model = ProductCompatibility
        fields = [
            "id",
            "source_product",
            "source_slug",
            "target_product",
            "target_slug",
            "compatibility_type",
            "compatibility_type_code",
            "notes",
            "verification_status",
            "verification_source",
            "verified_at",
            "verified_by",
            "is_active",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["verified_at", "verified_by"]

    def validate(self, attrs: dict[str, Any]) -> dict[str, Any]:
        src = attrs.get("source_product") or getattr(self.instance, "source_product", None)
        tgt = attrs.get("target_product") or getattr(self.instance, "target_product", None)
        if src and tgt and src.pk == tgt.pk:
            raise serializers.ValidationError(
                "A product cannot have a compatibility relation with itself."
            )
        return attrs


class VariantCompatibilitySerializer(serializers.ModelSerializer):
    source_sku = serializers.CharField(source="source_variant.sku", read_only=True)
    target_sku = serializers.CharField(source="target_variant.sku", read_only=True)
    compatibility_type_code = serializers.CharField(
        source="compatibility_type.code", read_only=True
    )

    class Meta:
        model = VariantCompatibility
        fields = [
            "id",
            "source_variant",
            "source_sku",
            "target_variant",
            "target_sku",
            "compatibility_type",
            "compatibility_type_code",
            "notes",
            "verification_status",
            "verification_source",
            "verified_at",
            "verified_by",
            "is_active",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["verified_at", "verified_by"]

    def validate(self, attrs: dict[str, Any]) -> dict[str, Any]:
        src = attrs.get("source_variant") or getattr(self.instance, "source_variant", None)
        tgt = attrs.get("target_variant") or getattr(self.instance, "target_variant", None)
        if src and tgt and src.pk == tgt.pk:
            raise serializers.ValidationError(
                "A variant cannot have a compatibility relation with itself."
            )
        return attrs


class CompatibilityRuleSerializer(serializers.ModelSerializer):
    compatibility_type_code = serializers.CharField(
        source="compatibility_type.code", read_only=True
    )

    class Meta:
        model = CompatibilityRule
        fields = [
            "id",
            "code",
            "name",
            "description",
            "source_product_type",
            "target_product_type",
            "compatibility_type",
            "compatibility_type_code",
            "conditions",
            "priority",
            "is_active",
            "created_at",
            "updated_at",
        ]

    def validate_conditions(self, value: Any) -> dict[str, Any]:
        return validate_rule_conditions(value)


class ProductListSerializer(serializers.ModelSerializer):
    brand_name = serializers.CharField(source="brand.name", read_only=True)
    brand_slug = serializers.CharField(source="brand.slug", read_only=True)
    category_name = serializers.CharField(source="category.name", read_only=True)
    category_slug = serializers.CharField(source="category.slug", read_only=True)
    variants = ProductVariantSerializer(many=True, read_only=True)
    media = ProductMediaSerializer(source="gallery", many=True, read_only=True)

    class Meta:
        model = Product
        fields = [
            "id",
            "name",
            "slug",
            "product_type",
            "brand_name",
            "brand_slug",
            "category_name",
            "category_slug",
            "short_description",
            "image_url",
            "thumbnail_url",
            "is_featured",
            "warranty_months",
            "lead_time_days",
            "made_to_order",
            "personal_text_label",
            "personal_text_max",
            "min_order_quantity",
            "is_demo",
            "is_bundle",
            "bundle_discount_percent",
            "variants",
            "media",
        ]


class ProductDetailSerializer(ProductListSerializer):
    attributes = AttributeValueSerializer(many=True, read_only=True)
    grouped_specifications = serializers.SerializerMethodField()
    delivery_from_inr = serializers.SerializerMethodField()
    compatible_with = CompatibilitySerializer(many=True, read_only=True)
    key_facts = ProductKeyFactSerializer(many=True, read_only=True)
    printer_fit = ProductFitNoteSerializer(many=True, read_only=True)

    class Meta(ProductListSerializer.Meta):
        fields = [
            *ProductListSerializer.Meta.fields,
            "description_heading",
            "description",
            "key_features",
            "datasheet_url",
            "user_manual_url",
            "video_url",
            "model_3d_url",
            "highlights",
            "weight_grams",
            "dimensions_cm",
            "country_of_origin",
            "made_by_us",
            "manufacturer",
            "packer_importer",
            "meta_title",
            "meta_description",
            "attributes",
            "grouped_specifications",
            "compatible_with",
            "key_facts",
            "printer_fit",
            "delivery_from_inr",
        ]

    def to_representation(self, instance: Product) -> dict[str, Any]:
        """The staff API passes ``as_stored``, so that an edit never saves the public text."""
        data = super().to_representation(instance)
        if self.context.get("as_stored"):
            return data
        if instance.made_by_us or data["manufacturer"] or data["packer_importer"]:
            seller = current_seller()
            if instance.made_by_us:
                data["manufacturer"] = maker_text(seller)
            for name in ("manufacturer", "packer_importer"):
                data[name] = hide_legal_name(data[name], seller, seller.PLACE_PRODUCTS)
        return data

    @extend_schema_field(
        serializers.DecimalField(max_digits=10, decimal_places=2, allow_null=True)
    )
    def get_delivery_from_inr(self, obj: Any) -> str | None:
        """Delivery for one of the lightest variant; null if priced only at checkout."""
        weights = [v.weight_grams or obj.weight_grams for v in obj.variants.all() if v.is_active]
        lightest = min((weight for weight in weights if weight), default=obj.weight_grams)
        price = delivery_estimate(lightest)
        return None if price is None else str(price)

    @extend_schema_field(SpecificationGroupSchemaSerializer(many=True))
    def get_grouped_specifications(self, obj: Product) -> list[dict[str, Any]]:
        resolved = _attributes(self.context, obj)
        return group_resolved_attributes(resolved)


class AdminProductWriteSerializer(serializers.ModelSerializer):
    attributes = serializers.ListField(
        child=serializers.DictField(), required=False, write_only=True
    )

    class Meta:
        model = Product
        fields = [
            "id",
            "name",
            "slug",
            "product_type",
            "brand",
            "category",
            "short_description",
            "description_heading",
            "description",
            "key_features",
            "image_url",
            "thumbnail_url",
            "datasheet_url",
            "user_manual_url",
            "video_url",
            "model_3d_url",
            "highlights",
            "warranty_months",
            "lead_time_days",
            "made_to_order",
            "personal_text_label",
            "personal_text_max",
            "min_order_quantity",
            "weight_grams",
            "dimensions_cm",
            "country_of_origin",
            "made_by_us",
            "manufacturer",
            "packer_importer",
            "is_featured",
            "is_active",
            "is_bundle",
            "bundle_discount_percent",
            "meta_title",
            "meta_description",
            "attributes",
        ]


class AdminVariantWriteSerializer(serializers.ModelSerializer):
    class Meta:
        model = ProductVariant
        fields = [
            "id",
            "sku",
            "title",
            "price_inr",
            "mrp_inr",
            "sale_price_inr",
            "sale_starts_at",
            "sale_ends_at",
            "gst_rate",
            "hsn_code",
            "colour",
            "colour_hex",
            "material",
            "weight_grams",
            "dimensions_cm",
            "is_active",
        ]

    def validate(self, attrs: dict[str, Any]) -> dict[str, Any]:
        price = attrs.get("price_inr", getattr(self.instance, "price_inr", None))
        mrp = attrs.get("mrp_inr", getattr(self.instance, "mrp_inr", None))
        sale_price = attrs.get("sale_price_inr", getattr(self.instance, "sale_price_inr", None))
        starts_at = attrs.get("sale_starts_at", getattr(self.instance, "sale_starts_at", None))
        ends_at = attrs.get("sale_ends_at", getattr(self.instance, "sale_ends_at", None))
        if mrp is not None and price is not None and mrp < price:
            raise serializers.ValidationError(
                {"mrp_inr": "MRP must be greater than or equal to selling price."}
            )
        if sale_price is not None:
            if sale_price <= 0:
                raise serializers.ValidationError(
                    {"sale_price_inr": "Sale price must be greater than zero."}
                )
            if price is not None and sale_price >= price:
                raise serializers.ValidationError(
                    {"sale_price_inr": "Sale price must be less than regular selling price."}
                )
        if starts_at and ends_at and ends_at < starts_at:
            raise serializers.ValidationError(
                {"sale_ends_at": "Sale end time must be after sale start time."}
            )
        return attrs
