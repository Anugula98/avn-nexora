"""Customer reviews and questions: who may write, what the shop shows, what staff may do."""

from __future__ import annotations

from decimal import Decimal

import pytest
from django.contrib.auth.models import Group
from django.core.cache import cache
from django.db import IntegrityError, transaction
from django.test import Client
from django.urls import reverse
from rest_framework.test import APIClient

from accounts.models import User
from accounts.rbac import ROLE_PRODUCT_MANAGER, ensure_rbac_groups
from accounts.services import export_user_data, request_account_deletion
from audit.models import AuditLog
from catalog.models import Brand, Category, Product, ProductVariant
from checkout.models import Seller
from orders.models import Order, OrderLine, OrderStatusHistory
from reviews.models import ProductQuestion, ProductReview

pytestmark = pytest.mark.django_db
REVIEWS = "/api/v1/catalog/products/silk/reviews/"
QUESTIONS = "/api/v1/catalog/products/silk/questions/"


@pytest.fixture(autouse=True)
def _fresh_limits() -> None:
    cache.clear()


@pytest.fixture
def product() -> Product:
    product = Product.objects.create(
        name="Silk PLA",
        slug="silk",
        product_type="filament",
        brand=Brand.objects.create(name="B", slug="b"),
        category=Category.objects.create(name="C", slug="c"),
    )
    ProductVariant.objects.create(
        product=product, sku="S-1", title="1 kg", price_inr=Decimal("100.00")
    )
    return product


def _buyer(
    product: Product, email: str = "asha@example.com", status: str = Order.STATUS_DELIVERED
) -> User:
    Seller.objects.get_or_create(defaults={"state_name": "Karnataka"})
    user = User.objects.create_user(email=email, password="Str0ng-Pass-1", full_name="Asha Rao")
    order = Order.objects.create(
        user=user,
        customer_email=email,
        status=status,
        subtotal_inr=Decimal("100.00"),
        total_inr=Decimal("100.00"),
    )
    OrderLine.objects.create(
        order=order,
        variant=product.variants.get(),
        sku="S-1",
        name="Silk PLA",
        variant_title="1 kg",
        quantity=1,
        unit_price_inr=Decimal("100.00"),
        gst_rate=Decimal("0.00"),
        hsn_code="3916",
        line_total_inr=Decimal("100.00"),
    )
    if status != Order.STATUS_SHIPPED:
        OrderStatusHistory.objects.create(order=order, to_status=Order.STATUS_DELIVERED)
    return user


def _api(user: User | None = None) -> APIClient:
    client = APIClient()
    if user:
        client.force_authenticate(user)
    return client


def _manager() -> Client:
    ensure_rbac_groups()
    staff = User.objects.create_user(email="pm@avnnexora.in", password="x", is_staff=True)
    staff.groups.add(Group.objects.get(name=ROLE_PRODUCT_MANAGER))
    client = Client()
    client.force_login(staff)
    return client


def _run(client: Client, model: str, action: str, pk: int) -> None:
    url = reverse(f"admin:reviews_{model}_changelist")
    client.post(url, {"action": action, "_selected_action": [str(pk)]})


def test_only_customers_who_received_the_product_can_review_it(product: Product) -> None:
    data = {"rating": 5, "body": "Lovely"}
    assert _api().post(REVIEWS, data).status_code in (401, 403)
    stranger = User.objects.create_user(email="x@example.com", password="x")
    assert _api(stranger).post(REVIEWS, data).status_code == 400
    waiting = _buyer(product, "wait@example.com", Order.STATUS_SHIPPED)
    assert _api(waiting).post(REVIEWS, data).status_code == 400
    assert _api(_buyer(product)).post(REVIEWS, data).status_code == 201


@pytest.mark.parametrize("rating", [0, 6, "x"])
def test_a_rating_is_one_to_five(product: Product, rating: object) -> None:
    buyer = _buyer(product)
    assert _api(buyer).post(REVIEWS, {"rating": rating}).status_code == 400
    with pytest.raises(IntegrityError), transaction.atomic():
        ProductReview.objects.create(product=product, customer=buyer, display_name="A", rating=9)


def test_the_shop_shows_a_review_only_after_staff_published_it(product: Product) -> None:
    buyer = _buyer(product)
    _api(buyer).post(REVIEWS, {"rating": 4, "title": "Good", "body": "Smooth"})
    empty = _api().get(REVIEWS).json()
    assert (empty["results"], empty["summary"]["average"]) == ([], None)

    review = ProductReview.objects.get()
    _run(_manager(), "productreview", "publish_action", review.pk)
    shown = _api().get(REVIEWS)
    body = shown.json()
    assert body["summary"]["average"] == 4.0
    assert body["summary"]["count"] == 1
    assert body["summary"]["spread"] == {"5": 0, "4": 1, "3": 0, "2": 0, "1": 0}
    assert body["results"][0]["display_name"] == "Asha"
    assert "asha@example.com" not in shown.content.decode()
    assert "Rao" not in shown.content.decode()
    assert AuditLog.objects.filter(action="moderate", object_id=str(review.pk)).count() == 1

    _api(buyer).post(REVIEWS, {"rating": 1})  # writing again: staff read it again
    assert _api().get(REVIEWS).json()["results"] == []
    assert ProductReview.objects.get().rating == 1


def test_customers_see_their_own_review_and_whether_they_may_write_one(product: Product) -> None:
    mine = f"{REVIEWS}mine/"
    assert _api().get(mine).status_code in (401, 403)
    stranger = User.objects.create_user(email="x@example.com", password="x")
    assert _api(stranger).get(mine).json() == {"can_review": False, "review": None}
    buyer = _buyer(product)
    assert _api(buyer).get(mine).json() == {"can_review": True, "review": None}
    _api(buyer).post(REVIEWS, {"rating": 4, "title": "Good"})
    assert _api(buyer).get(mine).json()["review"] == {
        "rating": 4,
        "title": "Good",
        "body": "",
        "status": "pending",
    }
    assert _api(stranger).get(mine).json()["review"] is None


def test_staff_reply_but_never_change_or_add_a_review(product: Product) -> None:
    buyer = _buyer(product)
    _api(buyer).post(REVIEWS, {"rating": 2, "body": "Late"})
    review = ProductReview.objects.get()
    client = _manager()
    assert client.get(reverse("admin:reviews_productreview_add")).status_code == 403
    assert client.get(reverse("admin:reviews_productreview_import_csv_action")).status_code == 403
    change = reverse("admin:reviews_productreview_change", args=[review.pk])
    response = client.post(
        change, {"status": "published", "staff_reply": "Sorry!", "rating": "5", "body": "Great"}
    )
    assert response.status_code == 302
    review.refresh_from_db()
    assert (review.rating, review.body) == (2, "Late")
    assert (review.status, review.staff_reply) == ("published", "Sorry!")
    assert review.moderated_by is not None


def test_a_question_needs_an_answer_before_it_shows(product: Product) -> None:
    asker = User.objects.create_user(email="q@example.com", password="x")
    assert _api(asker).post(QUESTIONS, {"question": "Does it fit AMS?"}).status_code == 201
    question = ProductQuestion.objects.get()
    client = _manager()
    _run(client, "productquestion", "publish_action", question.pk)
    assert _api().get(QUESTIONS).json()["results"] == []
    change = reverse("admin:reviews_productquestion_change", args=[question.pk])
    assert client.post(change, {"status": "published", "answer": " "}).status_code == 200
    client.post(change, {"status": "published", "answer": "Yes"})
    results = _api().get(QUESTIONS).json()["results"]
    assert [(r["answer"], r["display_name"]) for r in results] == [("Yes", "Customer")]


def test_closing_the_account_removes_what_the_customer_wrote(product: Product) -> None:
    buyer = _buyer(product)
    _api(buyer).post(REVIEWS, {"rating": 5, "body": "Mine"})
    _api(buyer).post(QUESTIONS, {"question": "Any other colours?"})
    data = export_user_data(user=buyer)
    assert data["reviews"][0]["body"] == "Mine"
    assert data["questions"][0]["question"] == "Any other colours?"
    request_account_deletion(user=buyer, password="Str0ng-Pass-1")
    assert not ProductReview.objects.exists()
    assert not ProductQuestion.objects.exists()
