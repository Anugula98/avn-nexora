from rest_framework import serializers

from promotions.models import Coupon


class CouponSerializer(serializers.ModelSerializer):
    class Meta:
        model = Coupon
        fields = [
            "id",
            "code",
            "discount_type",
            "value",
            "valid_from",
            "valid_until",
            "min_cart_value_inr",
            "excluded_category_slugs",
            "excluded_brand_slugs",
            "per_user_limit",
            "total_limit",
            "times_redeemed",
            "is_active",
            "created_at",
        ]
        read_only_fields = ["id", "times_redeemed", "created_at"]
