"""Response shapes of the tracking API, published in the OpenAPI schema for the typed client."""

from rest_framework import serializers


class TrackingEventSerializer(serializers.Serializer):
    courier_status = serializers.CharField()
    location = serializers.CharField(allow_blank=True)
    description = serializers.CharField(allow_blank=True)
    occurred_at = serializers.DateTimeField()


class TrackedShipmentSerializer(serializers.Serializer):
    # Empty until the courier has accepted the shipment.
    awb_number = serializers.CharField(allow_null=True)
    courier = serializers.CharField(allow_blank=True)
    status = serializers.CharField()
    events = TrackingEventSerializer(many=True)


class DeliveryEstimateSerializer(serializers.Serializer):
    pin_code = serializers.CharField()
    serviceable = serializers.BooleanField()
    reason = serializers.CharField(allow_blank=True)
    estimated_days = serializers.IntegerField(allow_null=True)
    expected_delivery_date = serializers.DateField(allow_null=True)
    shipping_inr = serializers.DecimalField(max_digits=10, decimal_places=2, allow_null=True)
    carrier = serializers.CharField(allow_blank=True)


class OrderTrackingSerializer(serializers.Serializer):
    order_number = serializers.CharField()
    order_status = serializers.CharField()
    estimated_days = serializers.IntegerField(allow_null=True)
    expected_delivery_date = serializers.DateField(allow_null=True)
    shipment = TrackedShipmentSerializer(allow_null=True)
