import csv
import io
from decimal import Decimal, InvalidOperation
from typing import Any

from django.contrib import admin
from django.db.models import F, Q, QuerySet
from django.http import HttpRequest
from django.utils import timezone
from django.utils.dateparse import parse_datetime
from unfold.admin import ModelAdmin

from common.admin_mixins import CSVAdminMixin
from promotions.models import Coupon, CouponRedemption


class CouponStateFilter(admin.SimpleListFilter):
    """What a customer meets at the checkout today: switch, dates and limit together."""

    title = "state today"
    parameter_name = "state"

    def lookups(self, request: HttpRequest, model_admin: Any) -> list[tuple[str, str]]:
        return [
            ("live", "Works now"),
            ("scheduled", "Starts later"),
            ("expired", "Ended"),
            ("used_up", "Used up"),
        ]

    def queryset(self, request: HttpRequest, queryset: QuerySet[Coupon]) -> QuerySet[Coupon]:
        now = timezone.now()
        used_up = Q(total_limit__isnull=False, times_redeemed__gte=F("total_limit"))
        states = {
            "live": Q(is_active=True, valid_from__lte=now, valid_until__gte=now) & ~used_up,
            "scheduled": Q(valid_from__gt=now),
            "expired": Q(valid_until__lt=now),
            "used_up": used_up,
        }
        state = states.get(self.value() or "")
        return queryset.filter(state) if state else queryset


@admin.register(Coupon)
class CouponAdmin(CSVAdminMixin, ModelAdmin):
    list_display = (
        "code",
        "discount_type",
        "value",
        "valid_from",
        "valid_until",
        "min_cart_value_inr",
        "times_redeemed",
        "total_limit",
        "is_active",
    )
    list_editable = ("is_active",)
    list_filter = (CouponStateFilter, "discount_type", "is_active")
    search_fields = ("code",)
    csv_columns = [
        "code",
        "discount_type",
        "value",
        "valid_from",
        "valid_until",
        "min_cart_value_inr",
        "per_user_limit",
        "total_limit",
        "is_active",
    ]
    csv_sample_row = [
        "NEXORA10",
        "percentage",
        "10.00",
        "2026-01-01T00:00:00Z",
        "2026-12-31T23:59:59Z",
        "1000.00",
        "1",
        "100",
        "true",
    ]
    csv_filename_prefix = "coupons"

    def get_csv_row(self, obj: Coupon) -> list[str]:
        return [
            obj.code,
            obj.discount_type,
            str(obj.value),
            obj.valid_from.isoformat(),
            obj.valid_until.isoformat(),
            str(obj.min_cart_value_inr),
            str(obj.per_user_limit),
            str(obj.total_limit) if obj.total_limit is not None else "",
            str(obj.is_active).lower(),
        ]

    def import_csv_text(self, csv_text: str, request: HttpRequest) -> tuple[int, list[str]]:
        reader = csv.DictReader(io.StringIO(csv_text))
        valid_types = {choice[0] for choice in Coupon.DISCOUNT_TYPES}
        count = 0
        errors: list[str] = []
        for idx, row in enumerate(reader, start=2):
            code = (row.get("code") or "").strip().upper()
            discount_type = (row.get("discount_type") or "").strip()
            if not code or discount_type not in valid_types:
                errors.append(f"Row {idx}: valid code and discount_type are required.")
                continue
            valid_from = parse_datetime((row.get("valid_from") or "").strip())
            valid_until = parse_datetime((row.get("valid_until") or "").strip())
            if not valid_from or not valid_until:
                errors.append(f"Row {idx}: valid_from and valid_until must be ISO datetimes.")
                continue
            try:
                value = Decimal((row.get("value") or "0").strip())
                min_cart = Decimal((row.get("min_cart_value_inr") or "0").strip())
                per_user = int((row.get("per_user_limit") or "1").strip())
                total_raw = (row.get("total_limit") or "").strip()
                total_limit = int(total_raw) if total_raw else None
            except (InvalidOperation, ValueError):
                errors.append(f"Row {idx}: invalid numeric fields.")
                continue
            Coupon.objects.update_or_create(
                code=code,
                defaults={
                    "discount_type": discount_type,
                    "value": value,
                    "valid_from": valid_from,
                    "valid_until": valid_until,
                    "min_cart_value_inr": min_cart,
                    "per_user_limit": per_user,
                    "total_limit": total_limit,
                    "is_active": (row.get("is_active") or "true").strip().lower()
                    in {"1", "true", "yes"},
                },
            )
            count += 1
        return count, errors


@admin.register(CouponRedemption)
class CouponRedemptionAdmin(CSVAdminMixin, ModelAdmin):
    list_display = ("coupon", "order_id", "customer_email", "discount_inr", "status")
    list_filter = ("status",)
    search_fields = ("coupon__code", "customer_email", "order__order_number")
