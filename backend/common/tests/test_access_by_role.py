"""Who may do what: every staff role, another customer and another company on every API route.

test_permission_matrix.py covers visitors and customers without a role. This file adds:

* each staff role on every staff route: allowed with the route's permission, refused without it;
* real records of one customer (order, invoice, return, ticket, quote, 3D file, company, ...) and
  four strangers who know their ids: a visitor, a customer, the admin of another verified company
  and a staff member whose role has nothing to do with them. None may read or change them.

Routes come from the URL resolver. A new customer route with an id fails
test_every_route_with_an_id_is_classified until it is listed here.
"""

from __future__ import annotations

import re
from decimal import Decimal
from types import SimpleNamespace

import pytest
from django.contrib.auth.models import Group
from django.core.cache import cache
from django.core.files.uploadedfile import SimpleUploadedFile
from django.utils import timezone
from rest_framework.test import APIClient

from accounts.models import Address, User
from accounts.rbac import ALL_ROLES, ROLE_CUSTOMER, ROLE_PERMISSIONS, ensure_rbac_groups
from b2b.models import (
    Organisation,
    OrganisationMembership,
    OrganisationPriceListItem,
    PurchaseOrder,
    PurchaseOrderLineItem,
    RequestForQuote,
    RFQLineItem,
    RFQMessage,
)
from catalog.models import Brand, Category, Product, ProductVariant
from common.testing import give_stock
from common.tests.test_permission_matrix import (
    CASES,
    PUBLIC,
    ROUTES,
    _call,
    _concrete,
    _is_rbac,
    _methods,
    _uses_feature_flag,
)
from invoices.services import issue_invoice_for_order
from orders.models import Order, OrderAddress, OrderLine
from printing.models import (
    ModelConfiguration,
    ModelFile,
    PersonalisedAsset,
    PersonalisedOrder,
    PersonalisedProductType,
    PrintColor,
    PrintDeliveryOption,
    PrintFinishOption,
    PrintInfillOption,
    PrintLayerHeight,
    PrintMaterial,
)
from quotations.models import QuoteRequest
from returns.models import ReturnPhoto, ReturnRequest, WarrantyRegistration
from support.models import ServiceRequest, SupportTicket, TicketAttachment, TicketMessage

STAFF_ROLES = [r for r in ALL_ROLES if r != ROLE_CUSTOMER]
STAFF_CASES = [c for c in CASES if _is_rbac(c[2])]
CUSTOMER_ROUTES = [(r, cb) for r, cb in ROUTES if not _is_rbac(cb)]

# Parameters that do not point at anybody's private record.
NOT_PRIVATE = {
    "slug",  # published catalogue, tax and CMS pages
    "pk",  # published CMS pages, images and documents
    "variant_id",  # catalogue variant; cart and wishlist rows are looked up by the signed-in user
    "session_token",  # checkout session: the random token is the key, as for a guest
    "token",  # unsubscribe link: the signed address in it is the key
}


def _params(route: str) -> list[tuple[str, str]]:
    return [(kind or "str", name) for kind, name in re.findall(r"<(?:(\w+):)?(\w+)>", route)]


PRIVATE_ROUTES = [
    (r, cb) for r, cb in CUSTOMER_ROUTES if any(n not in NOT_PRIVATE for _, n in _params(r))
]
PRIVATE_CASES = [(r, m) for r, cb in PRIVATE_ROUTES for m in _methods(cb)]
LIST_ROUTES = [r for r, cb in CUSTOMER_ROUTES if not _params(r) and "get" in _methods(cb)]

# Bodies that pass validation, so the answer shows the access check and not a missing field.
BODIES: dict[str, dict] = {
    "members/": {"role": "admin"},
    "rfqs/": {"title": "x", "lines": [{"description": "x", "quantity": 1}]},
    "purchase-orders/": {
        "po_number": "X-1",
        "lines": [{"description": "x", "quantity": 1, "unit_price_inr": "1.00"}],
    },
    "attachments/": {"file_name": "x.pdf", "storage_key": "x"},
    "messages/": {"body": "x"},
    "reply/": {"body": "x"},
    "transition/": {"status": "cancelled", "to_status": "cancelled"},
    "request-revision/": {"customer_notes": "x", "notes": "x"},
    "configure/": {
        "material_id": 1,
        "color_id": 1,
        "layer_height_id": 1,
        "infill_id": 1,
        "finish_id": 1,
        "delivery_option_id": 1,
    },
    "checkout/": {
        "recipient_name": "X",
        "phone": "9876543210",
        "line1": "1 Road",
        "city": "Pune",
        "state": "Maharashtra",
        "pin_code": "411001",
    },
}


@pytest.fixture
def roles(db):
    ensure_rbac_groups()


def _user(email: str, role: str = ROLE_CUSTOMER) -> User:
    user = User.objects.create_user(email=email, password="x-Long-pass-1")
    user.groups.add(Group.objects.get(name=role))
    return user


def _client(user: User | None) -> APIClient:
    client = APIClient(raise_request_exception=False)
    if user is not None:
        client.force_authenticate(user)
    return client


def _company(name: str, gstin: str, admin: User) -> Organisation:
    org = Organisation.objects.create(
        legal_name=name,
        gstin=gstin,
        address_line1="1 Road",
        city="Pune",
        state="Maharashtra",
        pin_code="411001",
        status=Organisation.STATUS_VERIFIED,
    )
    OrganisationMembership.objects.create(
        organisation=org, user=admin, role=OrganisationMembership.ROLE_ADMIN
    )
    return org


@pytest.fixture
def owner(roles, settings, tmp_path):
    """A customer with one record of every kind that has an id in the API."""
    settings.PRIVATE_STORAGE_ROOT = str(tmp_path)
    user = _user("victim@example.com")
    product = Product.objects.create(
        name="Motor",
        slug="motor",
        warranty_months=12,
        brand=Brand.objects.create(name="B", slug="b"),
        category=Category.objects.create(name="C", slug="c"),
    )
    variant = ProductVariant.objects.create(
        product=product, sku="MOT-1", title="24V", price_inr=Decimal("1500.00")
    )
    order = Order.objects.create(
        user=user,
        customer_email=user.email,
        status=Order.STATUS_PAID,
        subtotal_inr=1500,
        total_inr=1500,
    )
    OrderAddress.objects.create(
        order=order,
        recipient_name="Victim",
        phone="9876543210",
        line1="Secret Road 7",
        city="Pune",
        state="Maharashtra",
        pin_code="411001",
    )
    OrderLine.objects.create(
        order=order,
        variant=variant,
        sku=variant.sku,
        name="Motor",
        variant_title="24V",
        quantity=1,
        unit_price_inr=1500,
        gst_rate=18,
        hsn_code="8501",
        line_total_inr=1500,
    )
    invoice = issue_invoice_for_order(order_id=order.pk)
    address = Address.objects.create(
        user=user,
        recipient_name="Victim",
        phone="9876543210",
        line1="Secret Road 7",
        city="Pune",
        state="Maharashtra",
        pin_code="411001",
    )
    returned = ReturnRequest.objects.create(
        order=order, user=user, customer_email=user.email, reason="broken"
    )
    photo = ReturnPhoto.objects.create(
        return_request=returned,
        storage_key="p/1",
        file_name="victim-photo.jpg",
        content_type="image/jpeg",
        size_bytes=1,
    )
    warranty = WarrantyRegistration.objects.create(
        user_id=user.pk,
        customer_email=user.email,
        order=order,
        variant=variant,
        serial_number="SN-VICTIM",
        purchased_at=timezone.now(),
        expires_at=timezone.now() + timezone.timedelta(days=300),
    )
    ticket = SupportTicket.objects.create(
        customer=user,
        customer_email=user.email,
        subject="Victim ticket",
        category=SupportTicket.CATEGORY_CHOICES[0][0],
        first_response_due_at=timezone.now(),
        resolution_due_at=timezone.now(),
    )
    message = TicketMessage.objects.create(
        ticket=ticket, sender=user, direction=TicketMessage.DIR_INBOUND, body="private words"
    )
    attachment = TicketAttachment.objects.create(
        ticket=ticket,
        message=message,
        file_name="victim.pdf",
        content_type="application/pdf",
        size_bytes=1,
        storage_key="t/1",
        sha256="0" * 64,
    )
    service = ServiceRequest.objects.create(
        customer=user,
        customer_email=user.email,
        service_type=ServiceRequest._meta.get_field("service_type").choices[0][0],
        printer_model="X1",
        issue_description="private words",
    )
    file = ModelFile.objects.create(
        owner=user,
        original_name="victim.stl",
        format="stl",
        storage_key="m/1",
        status=ModelFile.STATUS_UPLOADED,
    )
    configuration = ModelConfiguration.objects.create(
        model_file=file,
        material=PrintMaterial.objects.create(name="T-PLA", code="t-pla"),
        color=PrintColor.objects.create(name="T-Black"),
        layer_height=PrintLayerHeight.objects.create(label="T-0.2", height_mm="0.2"),
        infill=PrintInfillOption.objects.create(label="T-20", percentage=20),
        finish=PrintFinishOption.objects.create(name="T-Raw"),
        delivery_option=PrintDeliveryOption.objects.create(name="T-Std", code="t-std"),
    )
    quote = QuoteRequest.objects.create(
        customer=user,
        customer_email=user.email,
        configuration_id=configuration.pk,
        model_file_id=file.pk,
    )
    personalised = PersonalisedOrder.objects.create(
        customer=user,
        product_type=PersonalisedProductType.objects.create(code="t-gift", name="T-Gift"),
        custom_text="private words",
    )
    asset = PersonalisedAsset.objects.create(
        personalised_order=personalised,
        role=PersonalisedAsset.ROLE_CUSTOMER_PHOTO,
        original_name="victim.png",
        mime_type="image/png",
        size_bytes=1,
        storage_key="a/1",
        checksum_sha256="0" * 64,
    )
    org = _company("Victim Pvt Ltd", "27AABCU9603R1ZM", user)
    OrganisationPriceListItem.objects.create(
        organisation=org, variant_id=variant.pk, negotiated_unit_price_inr=777
    )
    rfq = RequestForQuote.objects.create(
        organisation=org,
        requested_by=user,
        title="Victim RFQ",
        status=RequestForQuote.STATUS_QUOTED,
    )
    RFQLineItem.objects.create(rfq=rfq, description="x", quantity=1)
    RFQMessage.objects.create(rfq=rfq, sender=user, body="private words")
    po = PurchaseOrder.objects.create(
        organisation=org, po_number="PO-VICTIM", created_by=user, total_inr=100
    )
    PurchaseOrderLineItem.objects.create(
        purchase_order=po, description="x", quantity=1, unit_price_inr=100, line_total_inr=100
    )
    return SimpleNamespace(
        user=user,
        variant=variant,
        order=order,
        configuration=configuration,
        warranty=warranty,
        ids={
            ("int", "address_id"): address.pk,
            ("int", "invoice_id"): invoice.pk,
            ("int", "order_id"): order.pk,
            ("str", "order_number"): order.order_number,
            ("int", "return_id"): returned.pk,
            ("int", "photo_id"): photo.pk,
            ("uuid", "ticket_id"): ticket.pk,
            ("int", "attachment_id"): attachment.pk,
            ("uuid", "request_id"): service.pk,
            ("uuid", "file_id"): file.pk,
            ("uuid", "quote_id"): quote.pk,
            ("uuid", "order_id"): personalised.pk,
            ("uuid", "asset_id"): asset.pk,
            ("uuid", "org_id"): org.pk,
            ("uuid", "rfq_id"): rfq.pk,
            ("uuid", "po_id"): po.pk,
        },
        # Words that may appear only in an answer to the owner.
        marks=[
            user.email,
            order.order_number,
            invoice.invoice_number,
            "Secret Road 7",
            "private words",
            "victim.stl",
            "Victim Pvt Ltd",
            quote.quote_number,
            personalised.order_number,
        ],
    )


def _path(route: str, ids: dict) -> str:
    for kind, name in _params(route):
        if (kind, name) in ids:
            route = re.sub(rf"<(?:{kind}:)?{name}>", str(ids[(kind, name)]), route)
    return _concrete(route)


# Routes that take a file.
UPLOADS = ("personalised/orders/<uuid:order_id>/assets/", "tickets/<uuid:ticket_id>/attachments/")


def _send(client: APIClient, method: str, route: str, owner: SimpleNamespace):
    path = _path(route, owner.ids)
    if route.endswith(UPLOADS):
        file = SimpleUploadedFile("x.png", b"x")
        return client.post(path, {"file": file, "role": "customer_photo"})
    return getattr(client, method)(path, _body(route, owner), format="json")


def _body(route: str, owner: SimpleNamespace) -> dict:
    body = next((b for end, b in BODIES.items() if route.endswith(end)), {})
    return {**body, "user_id": owner.user.pk} if route.endswith("members/") else body


STRANGERS = ["visitor", "customer", "other company", "unrelated staff"]


def _stranger(kind: str) -> APIClient:
    if kind == "visitor":
        return _client(None)
    if kind == "unrelated staff":
        return _client(_user("marketing@example.com", "Marketing"))
    user = _user("stranger@example.com")
    if kind == "other company":
        _company("Other Pvt Ltd", "29AABCU9603R1ZJ", user)
    return _client(user)


@pytest.mark.parametrize("role", STAFF_ROLES)
def test_staff_role_reaches_only_its_own_routes(roles, role):
    client = _client(_user("staff@example.com", role))
    held = {f"accounts.{p}" for p in ROLE_PERMISSIONS[role]}
    wrong = []
    for route, method, callback in STAFF_CASES:
        allowed = callback.cls.required_permission in held
        code = _call(client, method, route).status_code
        if _uses_feature_flag(callback) and code == 404:
            continue
        if code >= 500 or (code in (401, 403)) == allowed:
            wrong.append(f"{method.upper()} /{route} -> {code}, allowed={allowed}")
    assert not wrong, f"{role}:\n" + "\n".join(wrong)


def test_every_route_with_an_id_is_classified(owner):
    unknown = [
        r for r, _ in PRIVATE_ROUTES for p in _params(r) if p not in owner.ids and p[1] not in
        NOT_PRIVATE
    ]
    assert not unknown, f"Add a record for these to the owner fixture, or to NOT_PRIVATE: {unknown}"
    assert len(PRIVATE_CASES) > 45


def test_the_owner_can_read_every_record(owner):
    """The control: the ids are right, so a refusal below is about the caller."""
    client = _client(owner.user)
    wrong = {}
    for route, method in PRIVATE_CASES:
        if method == "get" and not route.endswith(("/download/", "/signed-download/")):
            res = client.get(_path(route, owner.ids))
            if res.status_code != 200:
                wrong[route] = (res.status_code, res.content[:120])
    assert not wrong


@pytest.mark.parametrize("stranger", STRANGERS)
def test_strangers_are_refused_on_every_record(owner, stranger):
    client = _stranger(stranger)
    wrong = []
    for route, method in PRIVATE_CASES:
        cache.clear()
        res = _send(client, method, route, owner)
        if res.status_code not in (401, 403, 404):
            wrong.append(f"{method.upper()} /{route} -> {res.status_code} {res.content[:120]!r}")
    assert not wrong, f"{stranger}:\n" + "\n".join(wrong)


@pytest.mark.parametrize("stranger", STRANGERS)
def test_lists_show_nothing_of_other_customers(owner, stranger):
    client = _stranger(stranger)
    wrong = []
    for route in LIST_ROUTES:
        cache.clear()
        res = client.get(_concrete(route))
        text = b"".join(res.streaming_content) if res.streaming else res.content
        found = [m for m in owner.marks if m.encode() in text]
        if res.status_code >= 500 or found:
            wrong.append(f"GET /{route} -> {res.status_code} {found}")
    assert not wrong


def test_a_signed_in_customer_never_gets_a_server_error(roles):
    client = _client(_user("plain@example.com"))
    wrong = []
    for route, method, callback in CASES:
        if _is_rbac(callback) or method in PUBLIC.get(route, set()):
            continue
        body = next((b for end, b in BODIES.items() if route.endswith(end)), {})
        cache.clear()
        res = getattr(client, method)(_concrete(route), body, format="json")
        if res.status_code >= 500:
            wrong.append(f"{method.upper()} /{route} -> {res.status_code}")
    assert not wrong


# Records named in the body instead of the address.


def test_warranty_needs_the_customers_own_order(owner):
    url = "/api/v1/warranty/register/"
    body = {"order_id": owner.order.pk, "variant_id": owner.variant.pk, "serial_number": "SN-NEW"}
    stranger = _client(_user("stranger@example.com"))
    assert stranger.post(url, body, format="json").status_code == 404
    assert stranger.post(url, {**body, "order_id": 999999}, format="json").status_code == 404

    mine = _client(owner.user)
    assert mine.post(url, {**body, "variant_id": 999999}, format="json").status_code == 400
    # The warranty length is the product's, whatever the customer sends.
    res = mine.post(url, {**body, "warranty_months": 1200}, format="json")
    assert res.status_code == 201
    assert WarrantyRegistration.objects.get(serial_number="SN-NEW").warranty_months == 12
    assert mine.post(url, body, format="json").status_code == 400  # already registered


def test_warranty_claim_needs_the_customers_own_registration(owner):
    url = "/api/v1/warranty/claims/"
    body = {"serial_number": "SN-VICTIM", "issue_description": "x"}
    assert _client(_user("s@example.com")).post(url, body, format="json").status_code == 400
    assert _client(owner.user).post(url, body, format="json").status_code == 201


def test_return_and_quote_need_the_customers_own_records(owner):
    client = _client(_user("stranger@example.com"))
    res = client.post(
        "/api/v1/returns/",
        {
            "order_id": owner.order.pk,
            "items": [{"variant_id": owner.variant.pk, "quantity": 1}],
            "reason": "x",
        },
        format="json",
    )
    assert res.status_code in (400, 404) and ReturnRequest.objects.count() == 1
    res = client.post(
        "/api/v1/quotations/", {"configuration_id": str(owner.configuration.pk)}, format="json"
    )
    assert res.status_code == 403


# Company accounts (found in session A5).


def test_a_company_admin_cannot_attach_other_customers(owner):
    """Attaching a person by number showed their email address and all their orders."""
    attacker = _user("attacker@example.com")
    client = _client(attacker)
    org_id = client.post(
        "/api/v1/b2b/organisations/register/",
        {
            "legal_name": "Attacker Pvt Ltd",
            "gstin": "29AABCU9603R1ZJ",
            "address_line1": "1 Road",
            "city": "Pune",
            "state": "Maharashtra",
            "pin_code": "411001",
        },
        format="json",
    ).json()["id"]
    Organisation.objects.filter(pk=org_id).update(status=Organisation.STATUS_VERIFIED)
    base = f"/api/v1/b2b/organisations/{org_id}/"
    body = {"user_id": owner.user.pk, "role": "buyer"}

    res = client.post(f"{base}members/", body, format="json")
    assert res.status_code == 403
    assert owner.user.email.encode() not in res.content
    assert owner.order.order_number.encode() not in client.get(f"{base}orders/").content
    # The shop's own staff can, after checking with the customer.
    staff = _client(_user("orders@example.com", "Order Manager"))
    assert staff.post(f"{base}members/", body, format="json").status_code == 201


def _purchase_order(client: APIClient, org_id, number: str, line: dict) -> str:
    base = f"/api/v1/b2b/organisations/{org_id}/purchase-orders/"
    res = client.post(base, {"po_number": number, "lines": [line]}, format="json")
    assert res.status_code == 201, res.content
    po = f"{base}{res.json()['id']}/"
    assert client.post(f"{po}approve/", {"approve": True}, format="json").status_code == 200
    return po


def test_a_company_cannot_order_at_its_own_prices(owner):
    """A purchase order with typed prices became an order to pay at those prices."""
    client = _client(owner.user)
    org_id = owner.ids[("uuid", "org_id")]
    catalogue = {"variant_id": owner.variant.pk, "description": "Motor", "quantity": 2}
    address = {"shipping_address": {"phone": "9999999999"}}
    give_stock(owner.variant.pk)
    before = Order.objects.count()

    for number, line in (
        ("PO-1", {**catalogue, "unit_price_inr": "1.00"}),
        ("PO-2", {"description": "Anything", "quantity": 1, "unit_price_inr": "1.00"}),
    ):
        po = _purchase_order(client, org_id, number, line)
        res = client.post(f"{po}convert/", address, format="json")
        assert res.status_code == 400, res.content
        assert Order.objects.count() == before

    # The company's agreed price (777) is fine, and staff may accept any price.
    po = _purchase_order(client, org_id, "PO-3", {**catalogue, "unit_price_inr": "777.00"})
    assert client.post(f"{po}convert/", address, format="json").status_code == 200
    po = _purchase_order(client, org_id, "PO-4", {**catalogue, "unit_price_inr": "500.00"})
    staff = _client(_user("orders@example.com", "Order Manager"))
    assert staff.post(f"{po}convert/", address, format="json").status_code == 200
