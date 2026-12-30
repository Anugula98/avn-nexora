"""Designed emails, and an email for every step a customer waits for (owner 2026-12-28)."""

from datetime import timedelta

import pytest
from django.core import mail
from django.test import Client
from django.urls import reverse
from django.utils import timezone

from accounts.models import User
from checkout.models import Seller
from common.testing import make_order
from invoices.models import Invoice
from notifications.design import HEADINGS, _blocks, html_email, rupees
from notifications.events import notify_order, queue_email
from notifications.models import EmailTemplate, NotificationLog
from notifications.services import DEFAULT_TEMPLATES, template_problem
from orders.models import Order, OrderAddress
from orders.services import cancel_order, transition
from payments.services import expire_unpaid_orders
from returns.services import (
    approve_return_request,
    create_return_request,
    inspect_and_decide_return,
)
from returns.tests.test_returns import _setup_delivered_order
from shipping.models import Shipment
from shipping.services import create_shipment_for_order, record_tracking_event

pytestmark = pytest.mark.django_db


@pytest.fixture
def send(django_capture_on_commit_callbacks):
    def run(action):
        mail.outbox.clear()
        with django_capture_on_commit_callbacks(execute=True):
            result = action()
        return result

    return run


def html(message) -> str:
    return next(str(content) for content, kind in message.alternatives if kind == "text/html")


def subjects() -> list[str]:
    return [str(m.subject) for m in mail.outbox]


def test_every_email_has_words_a_heading_and_a_row_in_admin():
    events = {key for key, _ in EmailTemplate.EVENT_CHOICES}
    assert events == set(DEFAULT_TEMPLATES) == set(HEADINGS)
    rows = EmailTemplate.objects.values_list("event_key", "subject_template", "body_template")
    saved = {event: (subject, body) for event, subject, body in rows}
    assert saved == DEFAULT_TEMPLATES  # the migration writes what the code would
    assert not [t for pair in DEFAULT_TEMPLATES.values() for t in pair if template_problem(t)]


@pytest.mark.parametrize(
    ("value", "shown"),
    [("0", "₹0.00"), ("748", "₹748.00"), ("5499.5", "₹5,499.50"), ("1234567.89", "₹12,34,567.89")],
)
def test_amounts_are_written_the_indian_way(value, shown):
    assert rupees(value) == shown


def test_a_link_on_its_own_line_is_a_button_and_others_stay_text():
    blocks = _blocks("Hello.\nSee it: https://a.example/x?b=1#code=2\n\nOr read https://a.example/y")
    assert blocks == [
        {"text": "Hello."},
        {"url": "https://a.example/x?b=1#code=2", "label": "See it"},
        {"text": "Or read https://a.example/y"},
    ]


def test_the_order_email_shows_the_order_and_the_shop(send, settings):
    settings.DEFAULT_FROM_EMAIL = "info@shop.example"
    Seller.objects.update_or_create(
        is_default=True, defaults={"trade_name": "Asha & Co", "contact_email": "help@shop.example"}
    )
    order = make_order("5499.00", customer_email="a@demo.invalid", customer_name="Asha <b>")
    send(lambda: notify_order(EmailTemplate.EVENT_ORDER_PAID, order))
    message = mail.outbox[0]
    page = html(message)
    assert "₹5,499.00" in page
    assert order.order_number in page
    assert "Asha &lt;b&gt;" in page and "<b>" not in page  # a name cannot add code
    assert page.count("&#10003;") == 2  # order placed and payment confirmed
    assert "Packed &amp; Processed" in page
    assert ">See your order</a>" in page
    assert "help@shop.example" in message.reply_to
    assert "info@shop.example" in message.from_email and "info@shop.example" != message.from_email
    assert "<table" not in message.body  # the plain text is still there


def test_the_invoice_is_attached(tmp_path, settings, send):
    settings.MEDIA_ROOT = tmp_path
    order, _, _ = send(lambda: _setup_delivered_order("printer"))
    number = Invoice.objects.get(order=order).invoice_number
    message = next(m for m in mail.outbox if m.subject.startswith("Invoice"))
    name, content, kind = message.attachments[0]
    assert name == f"{number.replace('/', '_')}.pdf"
    assert kind == "application/pdf" and content.startswith(b"%PDF")


def test_cancelling_a_paid_order_says_what_is_refunded(tmp_path, settings, send):
    settings.MEDIA_ROOT = tmp_path
    order, _, _ = _setup_delivered_order("printer")
    Order.objects.filter(pk=order.pk).update(status=Order.STATUS_PROCESSING)
    send(lambda: cancel_order(order.pk, reason="staff only words"))
    assert subjects()[0] == f"Cancelled: your order {order.order_number}"
    assert f"refunding ₹{order.total_inr}" in mail.outbox[0].body
    assert "staff only words" not in mail.outbox[0].body + html(mail.outbox[0])


def test_cancelling_an_unpaid_order_says_nothing_was_charged(send):
    order = make_order("100.00", customer_email="a@demo.invalid")
    send(lambda: cancel_order(order.pk))
    assert "You were not charged." in mail.outbox[0].body


def test_an_order_that_was_never_paid_gets_its_own_email(send):
    order = make_order("100.00", customer_email="a@demo.invalid")
    Order.objects.filter(pk=order.pk).update(created_at=timezone.now() - timedelta(hours=2))
    send(expire_unpaid_orders)
    assert subjects() == [f"Payment not completed for order {order.order_number}"]


def test_booking_a_courier_sends_shipped_only(send):
    order = make_order("100.00", customer_email="a@demo.invalid", status=Order.STATUS_PAID)
    send(lambda: create_shipment_for_order(order_id=order.pk))
    assert subjects() == [f"Shipped: your order {order.order_number}"]


def _shipped() -> Order:
    order = make_order("100.00", customer_email="a@demo.invalid", status=Order.STATUS_SHIPPED)
    Shipment.objects.create(
        order=order, awb_number="AWB-9", courier="Delhivery", status=Shipment.STATUS_IN_TRANSIT
    )
    return order


def _courier(status: str, key: str, days_ago: int = 0, note: str = "") -> None:
    record_tracking_event(
        awb_number="AWB-9",
        courier_status=status,
        event_key=key,
        description=note,
        occurred_at=timezone.now() - timedelta(days=days_ago),
    )


def test_out_for_delivery_is_told_once_a_day(send):
    order = _shipped()
    send(lambda: (_courier("Out for Delivery", "1"), _courier("out_for_delivery", "2")))
    assert subjects() == [f"Arriving today: your order {order.order_number}"]
    assert "AWB-9" in mail.outbox[0].body


def test_old_news_from_the_courier_is_not_told(send):
    _shipped()
    send(lambda: _courier("out_for_delivery", "1", days_ago=2))
    assert mail.outbox == []


def _alerts_to(address: str) -> None:
    Seller.objects.update_or_create(
        is_default=True,
        defaults={"order_alert_emails": address, "contact_email": ""},
    )


def test_a_failed_delivery_is_told_to_the_customer_and_the_shop_once(send):
    order = _shipped()
    OrderAddress.objects.create(
        order=order,
        recipient_name="Asha Rao",
        line1="12 Example Road",
        city="Bengaluru",
        state="Karnataka",
        pin_code="560001",
        phone="9000000000",
    )
    _alerts_to("shop@demo.invalid")
    note = "Customer not available"
    send(lambda: (_courier("undelivered", "1", note=note), _courier("Undelivered", "2")))
    told = {email.to[0]: email for email in mail.outbox}
    assert len(mail.outbox) == 2
    customer, shop = told["a@demo.invalid"], told["shop@demo.invalid"]
    assert customer.subject == f"The courier could not deliver your order {order.order_number}"
    assert note in customer.body and "AWB-9" in customer.body
    assert shop.subject == f"Delivery failed: order {order.order_number}"
    assert note in shop.body and "9000000000" in shop.body and "/orders/order/" in shop.body


def test_a_failed_delivery_is_told_once_without_an_address_for_alerts(send):
    _shipped()
    _alerts_to("")
    send(lambda: (_courier("undelivered", "1"), _courier("undelivered-2nd attempt", "2")))
    assert [email.to for email in mail.outbox] == [["a@demo.invalid"]]
    assert "Note from the courier" not in mail.outbox[0].body


def test_an_old_failed_delivery_or_one_of_a_delivered_order_is_not_told(send):
    order = _shipped()
    send(lambda: _courier("undelivered", "1", days_ago=2))
    assert mail.outbox == []
    Order.objects.filter(pk=order.pk).update(status=Order.STATUS_DELIVERED)
    send(lambda: _courier("undelivered", "2"))
    assert mail.outbox == []


def test_the_next_failed_attempt_is_told_again(send):
    _shipped()
    _alerts_to("shop@demo.invalid")
    send(lambda: _courier("undelivered", "1"))
    NotificationLog.objects.update(created_at=timezone.now() - timedelta(days=1))
    send(lambda: _courier("undelivered", "2"))
    assert len(mail.outbox) == 2


def test_a_refused_return_is_told_and_not_as_a_delivery(tmp_path, settings, send):
    settings.MEDIA_ROOT = tmp_path
    order, var, _ = _setup_delivered_order("printer")

    def refuse():
        ret = create_return_request(
            order_id=order.pk, items=[{"variant_id": var.pk, "quantity": 1}], reason="defective"
        )
        approve_return_request(return_id=ret.pk)
        inspect_and_decide_return(return_id=ret.pk, decision="reject", notes="customer lied")

    send(refuse)
    n = order.order_number
    assert subjects() == [
        f"Return request received for order {n}",
        f"Return approved for order {n}",
        f"About your return for order {n}",
    ]
    assert not any("customer lied" in m.body + html(m) for m in mail.outbox)


def test_an_email_that_is_switched_off_is_not_sent(send):
    EmailTemplate.objects.filter(event_key="order_processing").update(is_active=False)
    order = make_order("100.00", customer_email="a@demo.invalid", status=Order.STATUS_PAID)
    send(lambda: transition(order.pk, Order.STATUS_PROCESSING))
    assert mail.outbox == []
    assert NotificationLog.objects.get(event_key="order_processing").status == "skipped"


def test_emails_with_their_own_text_are_designed_too(send):
    send(lambda: queue_email(recipients=["a@demo.invalid"], subject="News", body="<i>Hi</i>"))
    assert "&lt;i&gt;Hi&lt;/i&gt;" in html(mail.outbox[0])


def test_a_mistake_in_a_name_is_refused():
    assert "{ordernumber}" in template_problem("Hi {ordernumber}")
    assert "bracket" in template_problem("Hi {order_number")
    assert "{order_number.x}" in template_problem("{order_number.x}")
    assert template_problem("Hi {order_number}") == ""


def test_staff_see_a_preview_and_a_mistake_is_not_saved(client: Client):
    template = EmailTemplate.objects.get(event_key="order_shipped")
    preview = reverse("admin:notifications_emailtemplate_preview", args=[template.pk])
    assert client.get(preview).status_code == 302  # not for visitors
    client.force_login(User.objects.create_superuser(email="b@demo.invalid", password="x"))
    response = client.get(preview)
    assert "Your order is on its way" in response.content.decode()
    assert response["X-Frame-Options"] == "SAMEORIGIN"
    change = reverse("admin:notifications_emailtemplate_change", args=[template.pk])
    assert preview in client.get(change).content.decode()
    data = {"event_key": "order_shipped", "subject_template": "x {oops}", "body_template": "y"}
    assert "Unknown name: {oops}" in client.post(change, data).content.decode()
    template.refresh_from_db()
    assert "oops" not in template.subject_template
    assert mail.outbox == []


def test_an_order_without_products_or_address_still_makes_an_email():
    page = html_email(event_key="order_paid", subject="S", body="B", order=None)
    assert "Delivery to" not in page and "Total" not in page
