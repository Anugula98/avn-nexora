"""Emails that go out because time has passed, the unsubscribe page, order alerts and welcome."""

import re
import uuid
from datetime import datetime, timedelta
from decimal import Decimal
from unittest import mock

import pytest
from django.core import mail
from django.core.exceptions import ValidationError
from django.test import Client
from django.utils import timezone

from accounts.models import User
from accounts.services import generate_email_verification_token, verify_email_token
from cart.models import Cart, CartItem
from checkout.models import Seller
from common.flags import set_flag
from common.testing import give_stock, make_order, make_variant
from notifications.models import EmailOptOut, EmailTemplate, NotificationLog
from notifications.reminders import send_reminders
from notifications.unsubscribe import unsubscribe_url
from orders.models import Order, OrderLine, OrderStatusHistory
from orders.services import transition
from quotations.models import QuoteRequest
from reviews.models import ProductReview

pytestmark = pytest.mark.django_db
TO = "asha@demo.invalid"
NOON = timezone.make_aware(datetime(2026, 12, 28, 12, 0))


@pytest.fixture
def user() -> User:
    return User.objects.create_user(
        email=TO, password="x-Pass-1", full_name="Asha Rao", is_email_verified=True
    )


@pytest.fixture
def run(django_capture_on_commit_callbacks):
    def go(action=lambda: send_reminders(NOON)):
        mail.outbox.clear()
        with django_capture_on_commit_callbacks(execute=True):
            action()
        return list(mail.outbox)

    return go


def _delivered(user, days: int = 6, variant=None) -> Order:
    variant = variant or make_variant()
    order = make_order(
        "100.00", customer_email=TO, user=user, status=Order.STATUS_DELIVERED, customer_name="Asha"
    )
    OrderLine.objects.create(
        order=order, variant=variant, sku=variant.sku, name=variant.product.name, quantity=1,
        unit_price_inr=Decimal("100.00"), gst_rate=Decimal("0"),
        line_total_inr=Decimal("100.00"),
    )  # fmt: skip
    history = OrderStatusHistory.objects.create(order=order, to_status=Order.STATUS_DELIVERED)
    OrderStatusHistory.objects.filter(pk=history.pk).update(created_at=NOON - timedelta(days=days))
    return order


# --- reviews -----------------------------------------------------------------------------------


def test_a_review_is_asked_for_once(run, user):
    order = _delivered(user)
    slug = order.lines.get().variant.product.slug
    sent = run()
    assert [m.to for m in sent] == [[TO]]
    assert f"/products/{slug}#reviews" in sent[0].body
    assert run() == []


@pytest.mark.parametrize("days", [2, 20])
def test_no_review_request_too_early_or_too_late(run, user, days):
    _delivered(user, days)
    assert run() == []


def test_no_review_request_for_a_guest_or_a_reviewed_product(run, user):
    _delivered(None)
    done = _delivered(user)
    ProductReview.objects.create(
        product=done.lines.get().variant.product, customer=user, rating=5, display_name="Asha"
    )
    assert run() == []


def test_two_orders_in_a_week_ask_once(run, user):
    _delivered(user, 6)
    _delivered(user, 7)
    assert len(run()) == 1


def test_no_review_request_after_a_return(run, user):
    order = _delivered(user)
    Order.objects.filter(pk=order.pk).update(status=Order.STATUS_RETURN_REQUESTED)
    assert run() == []


# --- carts -------------------------------------------------------------------------------------


def _cart(user, hours: int = 30, stock: int = 5) -> Cart:
    variant = make_variant()
    if stock:
        give_stock(variant.pk, stock)
    cart = Cart.objects.create(user_id=user.pk)
    CartItem.objects.create(cart=cart, variant_id=variant.pk, quantity=2, unit_price_snapshot=1)
    CartItem.objects.filter(cart=cart).update(updated_at=NOON - timedelta(hours=hours))
    return cart


def test_a_forgotten_cart_is_told_once(run, user):
    cart = _cart(user)
    sent = run()
    assert len(sent) == 1
    assert "2 x " in sent[0].body and "/cart" in sent[0].body
    assert run() == []
    assert CartItem.objects.get(cart=cart).unit_price_snapshot == 1  # the cart is only read


@pytest.mark.parametrize("hours", [3, 100])
def test_no_cart_reminder_too_early_or_too_late(run, user, hours):
    _cart(user, hours)
    assert run() == []


def test_no_cart_reminder_for_what_is_sold_out(run, user):
    _cart(user, stock=0)
    assert run() == []


def test_no_cart_reminder_while_ordering_is_paused(run, user):
    _cart(user)
    set_flag("ordering_paused", True)
    try:
        assert run() == []
    finally:
        set_flag("ordering_paused", False)  # the cache outlives the test's database
    assert len(run()) == 1  # still told once ordering is open again, if the cart is recent


def test_no_cart_reminder_after_an_order(run, user):
    _cart(user)
    order = make_order("100.00", customer_email=TO, user=user)
    Order.objects.filter(pk=order.pk).update(created_at=NOON - timedelta(hours=1))
    assert run() == []


def test_no_cart_reminder_to_an_address_nobody_confirmed(run, user):
    _cart(user)
    User.objects.filter(pk=user.pk).update(is_email_verified=False)
    assert run() == []


# --- late deliveries and quotes ----------------------------------------------------------------


def test_a_late_delivery_is_told_once(run):
    day = timezone.localdate(NOON)
    late = make_order(
        customer_email=TO, status=Order.STATUS_SHIPPED,
        expected_delivery_date=day - timedelta(days=1),
    )  # fmt: skip
    for status, days in (("delivered", 1), ("shipped", 0), ("shipped", 30), ("cancelled", 1)):
        make_order(
            customer_email=TO, status=status, expected_delivery_date=day - timedelta(days=days)
        )
    sent = run()
    assert [m.subject for m in sent] == [f"Your order {late.order_number} is running late"]
    assert "27 December 2026" in sent[0].body
    assert run() == []


def _quote(user, ends_in: int, quoted_ago: int = 100) -> QuoteRequest:
    quote = QuoteRequest.objects.create(
        customer=user, customer_email=TO, configuration_id=uuid.uuid4(),
        model_file_id=uuid.uuid4(), status=QuoteRequest.STATUS_QUOTED,
        final_total_inr=Decimal("1180.00"), expires_at=NOON + timedelta(hours=ends_in),
    )  # fmt: skip
    QuoteRequest.objects.filter(pk=quote.pk).update(updated_at=NOON - timedelta(hours=quoted_ago))
    return quote


def test_a_quote_that_ends_soon_is_told_once_per_end_date(run, user):
    quote = _quote(user, 40)
    sent = run()
    assert [m.subject for m in sent] == [f"Your quote {quote.quote_number} ends soon"]
    assert "₹1180.00" in sent[0].body and f"/quotes/{quote.pk}" in sent[0].body
    assert run() == []


def test_no_quote_reminder_when_it_is_far_off_over_or_new(run, user):
    _quote(user, 100)
    _quote(user, -1)
    _quote(user, 40, quoted_ago=3)
    assert run() == []


# --- the job -----------------------------------------------------------------------------------


@pytest.mark.parametrize("hour", [2, 9, 19, 23])
def test_nothing_goes_out_at_night(run, user, hour):
    _cart(user)
    assert run(lambda: send_reminders(NOON.replace(hour=hour))) == []


def test_a_switched_off_reminder_saves_nothing(run, user):
    EmailTemplate.objects.filter(event_key="cart_reminder").update(is_active=False)
    _cart(user)
    assert run() == []
    assert not NotificationLog.objects.exists()


def test_one_kind_that_fails_does_not_stop_the_others(run, user):
    _cart(user)

    def go():
        broken = mock.Mock(side_effect=RuntimeError("broken"), __name__="broken")
        with (
            mock.patch("notifications.reminders.send_review_requests", broken),
            pytest.raises(RuntimeError),
        ):
            send_reminders(NOON)

    assert len(run(go)) == 1


# --- unsubscribe -------------------------------------------------------------------------------


def test_unsubscribing_needs_a_click_and_then_works(run, user):
    _cart(user)
    message = run()[0]
    link = re.search(r"Unsubscribe: (\S+)", message.body).group(1)
    assert message.extra_headers["List-Unsubscribe"] == f"<{link}>"
    path = "/" + link.split("/", 3)[3]
    client = Client(enforce_csrf_checks=True)
    assert "Stop these emails?" in client.get(path).content.decode()
    assert not EmailOptOut.objects.exists()  # a mail scanner that opens links changes nothing
    assert "You are unsubscribed" in client.post(path).content.decode()
    client.post(path)
    assert EmailOptOut.objects.get().email == TO

    NotificationLog.objects.all().delete()
    _delivered(user)
    assert run() == []
    make = make_order(customer_email=TO)
    assert len(run(lambda: transition(make.pk, Order.STATUS_PAID))) == 1  # order emails go on


def test_an_email_queued_before_unsubscribing_is_not_sent(run, user):
    _cart(user)
    with mock.patch("notifications.events._enqueue"):
        run()
    EmailOptOut.objects.create(email=TO)
    from notifications.services import send_queued_email

    assert send_queued_email(NotificationLog.objects.get().pk) == "skipped"


def test_a_made_up_link_unsubscribes_nobody(client):
    path = "/" + unsubscribe_url(TO).split("/", 3)[3]
    assert client.post(path[:-3] + "x/").status_code == 400
    assert not EmailOptOut.objects.exists()


# --- order alert and welcome -------------------------------------------------------------------


def _alerts(messages) -> list:
    return [m for m in messages if m.subject.startswith("New order")]


def test_the_shop_hears_about_a_paid_order(run):
    Seller.objects.update_or_create(
        is_default=True,
        defaults={"contact_email": "info@shop.example", "order_alert_emails": "a@x.in, b@x.in"},
    )
    order = make_order("748.00", customer_email=TO, customer_name="Asha")
    alerts = _alerts(run(lambda: transition(order.pk, Order.STATUS_PAID)))
    assert [m.to for m in alerts] == [["a@x.in"], ["b@x.in"]]
    assert alerts[0].subject == f"New order {order.order_number}: ₹748.00"
    assert alerts[0].reply_to == [TO]  # an answer goes to the customer
    assert f"/admin/orders/order/{order.pk}/change/" in alerts[0].body
    page = str(alerts[0].alternatives[0][0])
    assert "Hello" not in page and "Need help?" not in page
    assert _alerts(run(lambda: transition(order.pk, Order.STATUS_PROCESSING))) == []


def test_without_a_choice_the_alert_goes_to_the_shops_email(run):
    Seller.objects.update_or_create(
        is_default=True, defaults={"contact_email": "info@shop.example"}
    )
    order = make_order(customer_email=TO)
    alerts = _alerts(run(lambda: transition(order.pk, Order.STATUS_PAID)))
    assert [m.to for m in alerts] == [["info@shop.example"]]


def test_alert_addresses_are_checked():
    seller = Seller(order_alert_emails="a@x.in; b@x.in")
    with pytest.raises(ValidationError, match="comma"):
        Seller._meta.get_field("order_alert_emails").clean(seller.order_alert_emails, seller)


def test_welcome_comes_once_after_confirming_the_address(run):
    user = User.objects.create_user(email=TO, password="x-Pass-1", full_name="Asha")
    token = generate_email_verification_token(user)
    sent = run(lambda: verify_email_token(token=token))
    assert [m.subject for m in sent] == ["Welcome to AVN Nexora"]
    assert "Hello Asha" in str(sent[0].alternatives[0][0])
    assert run(lambda: verify_email_token(token=token)) == []
