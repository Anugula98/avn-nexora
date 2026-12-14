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


class OrderTrackingSerializer(serializers.Serializer):
    order_number = serializers.CharField()
    order_status = serializers.CharField()
    shipment = TrackedShipmentSerializer(allow_null=True)
