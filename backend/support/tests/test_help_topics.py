"""Questions and answers for the Support page."""

from __future__ import annotations

import pytest
from rest_framework.test import APIClient

from support.models import HelpArticle, HelpTopic

pytestmark = pytest.mark.django_db
KB = "/api/v1/support/kb/"


def test_starting_answers_stay_hidden_until_staff_show_them() -> None:
    assert HelpArticle.objects.exclude(review_note="").count() == 11
    assert APIClient().get(KB).json() == []
    HelpArticle.objects.filter(slug__in=["how-to-return", "delivery-cost"]).update(
        is_published=True
    )
    shown = APIClient().get(KB).json()
    assert [item["topic_name"] for item in shown] == ["Orders and delivery", "Returns"]
    assert "review_note" not in shown[0]
    assert len(APIClient().get(KB, {"q": "orders and"}).json()) == 1  # the topic counts too


def test_answers_and_topics_can_be_edited_in_wagtail(admin_client) -> None:
    article, topic = HelpArticle.objects.all()[0], HelpTopic.objects.all()[0]
    for path in (
        "helparticle/", f"helparticle/edit/{article.pk}/", "helptopic/",
        f"helptopic/edit/{topic.pk}/",
    ):
        assert admin_client.get(f"/cms-admin/snippets/support/{path}").status_code == 200


@pytest.mark.parametrize("category", ["custom_print", "return"])
def test_new_ticket_topics_are_accepted(category: str, django_user_model) -> None:
    client = APIClient()
    client.force_authenticate(
        django_user_model.objects.create_user(email="a@example.com", password="x" * 12)
    )
    sent = {"subject": "Help", "category": category, "body": "Please"}
    assert client.post("/api/v1/support/tickets/", sent, format="json").status_code == 201
