from __future__ import annotations

from django.db import models

from common.db_constraints import non_negative, positive


class Cart(models.Model):
    user_id = models.PositiveBigIntegerField(null=True, blank=True, unique=True, db_index=True)
    session_key = models.CharField(max_length=64, null=True, blank=True, unique=True, db_index=True)
    updated_at = models.DateTimeField(auto_now=True)

    def owner_key(self) -> str:
        if self.user_id is not None:
            return f"user:{self.user_id}"
        return f"session:{self.session_key}"


class CartItem(models.Model):
    cart = models.ForeignKey(Cart, on_delete=models.CASCADE, related_name="items")
    variant_id = models.PositiveBigIntegerField(db_index=True)
    quantity = models.PositiveIntegerField(default=1)
    unit_price_snapshot = models.DecimalField(max_digits=12, decimal_places=2)
    # What the customer wants on a personalised product, the same on every piece of this line.
    # The same product with another text is another line.
    personal_text = models.CharField(max_length=120, blank=True, default="", db_default="")
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        unique_together = [("cart", "variant_id", "personal_text")]
        ordering = ["id"]
        constraints = [
            *positive("cartitem", "quantity"),
            *non_negative("cartitem", "unit_price_snapshot"),
        ]


class WishlistItem(models.Model):
    user_id = models.PositiveBigIntegerField(db_index=True)
    variant_id = models.PositiveBigIntegerField(db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = [("user_id", "variant_id")]
        ordering = ["-created_at"]
