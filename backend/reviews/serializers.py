from __future__ import annotations

from rest_framework import serializers

from reviews.models import ProductQuestion, ProductReview


class ReviewInputSerializer(serializers.Serializer):
    rating = serializers.IntegerField(min_value=1, max_value=5)
    title = serializers.CharField(max_length=120, required=False, allow_blank=True)
    body = serializers.CharField(max_length=3000, required=False, allow_blank=True)


class OwnReviewSerializer(serializers.ModelSerializer):
    class Meta:
        model = ProductReview
        fields = ["rating", "title", "body", "status"]


class MyReviewSerializer(serializers.Serializer):
    can_review = serializers.BooleanField()
    review = OwnReviewSerializer(allow_null=True)


class QuestionInputSerializer(serializers.Serializer):
    question = serializers.CharField(min_length=5, max_length=1000)


class PublicReviewSerializer(serializers.ModelSerializer):
    class Meta:
        model = ProductReview
        fields = ["id", "display_name", "rating", "title", "body", "staff_reply", "created_at"]


class PublicQuestionSerializer(serializers.ModelSerializer):
    class Meta:
        model = ProductQuestion
        fields = ["id", "display_name", "question", "answer", "created_at"]


class RatingSummarySerializer(serializers.Serializer):
    average = serializers.FloatField(allow_null=True)
    count = serializers.IntegerField()
    spread = serializers.DictField(child=serializers.IntegerField())


class ReviewListSerializer(serializers.Serializer):
    summary = RatingSummarySerializer()
    page = serializers.IntegerField()
    pages = serializers.IntegerField()
    results = PublicReviewSerializer(many=True)


class QuestionListSerializer(serializers.Serializer):
    page = serializers.IntegerField()
    pages = serializers.IntegerField()
    results = PublicQuestionSerializer(many=True)


class SavedForModerationSerializer(serializers.Serializer):
    status = serializers.CharField()
