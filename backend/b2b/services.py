from __future__ import annotations

import csv
import io
import re
from datetime import datetime, timedelta
from decimal import Decimal
from typing import Any

from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import Count, QuerySet, Sum
from django.utils import timezone

from accounts.rbac import has_permission
from audit.services import record_audit_event
from b2b.models import (
    BulkPriceTier,
    EnterpriseEnquiry,
    Organisation,
    OrganisationMembership,
    OrganisationPriceListItem,
    PurchaseOrder,
    PurchaseOrderLineItem,
    RequestForQuote,
    RFQAttachment,
    RFQLineItem,
    RFQMessage,
)
from catalog.services import get_variants_by_ids
from checkout.sellers import charges_gst, get_default_seller
from checkout.tax import TaxLineInput, calculate_gst_for_lines
from events.models import EventType
from events.services import emit
from inventory.services import commit_reservation
from invoices.services import get_invoices_for_order_ids, issue_invoice_for_order
from orders.models import Order, OrderAddress, OrderLine, OrderStatusHistory
from orders.services import CUSTOM_PRINT_HSN, emit_order_placed, list_orders_for_user_ids

GSTIN_REGEX = re.compile(r"^[0-9]{2}[A-Z]{5}[0-9]{4}[A-Z]{1}[1-9A-Z]{1}Z[0-9A-Z]{1}$")
PIN_REGEX = re.compile(r"^\d{6}$")


def validate_gstin_format(gstin: str) -> str:
    """Validate Indian 15-character GSTIN format only (no external government DB lookup)."""
    normalized = (gstin or "").strip().upper()
    if not GSTIN_REGEX.match(normalized):
        raise ValidationError(
            "Invalid GSTIN format. Expected 15-character Indian GSTIN (e.g. 27AABCU9603R1ZM)."
        )
    return normalized


@transaction.atomic
def register_organisation(*, user: Any, data: dict[str, Any]) -> Organisation:
    gstin = validate_gstin_format(str(data.get("gstin", "")))
    pin_code = str(data.get("pin_code", "")).strip()
    if not PIN_REGEX.match(pin_code):
        raise ValidationError("PIN code must be exactly 6 digits.")
    if Organisation.objects.filter(gstin=gstin).exists():
        raise ValidationError("An organisation with this GSTIN is already registered.")

    org = Organisation.objects.create(
        legal_name=str(data["legal_name"]).strip(),
        gstin=gstin,
        address_line1=str(data["address_line1"]).strip(),
        address_line2=str(data.get("address_line2", "")).strip(),
        city=str(data["city"]).strip(),
        state=str(data["state"]).strip(),
        pin_code=pin_code,
        status=Organisation.STATUS_PENDING,
    )
    OrganisationMembership.objects.create(
        organisation=org,
        user=user,
        role=OrganisationMembership.ROLE_ADMIN,
        is_active=True,
    )
    record_audit_event(
        action="create",
        model_name="b2b.Organisation",
        object_id=str(org.id),
        actor=user,
        new_values={"legal_name": org.legal_name, "gstin": org.gstin, "status": org.status},
    )
    return org


@transaction.atomic
def verify_organisation(
    *,
    organisation: Organisation,
    status: str,
    staff_user: Any,
) -> Organisation:
    if status not in (
        Organisation.STATUS_VERIFIED,
        Organisation.STATUS_REJECTED,
        Organisation.STATUS_SUSPENDED,
    ):
        raise ValidationError("Invalid verification status.")

    old_status = organisation.status
    organisation.status = status
    if status == Organisation.STATUS_VERIFIED:
        organisation.verified_by = staff_user
        organisation.verified_at = timezone.now()
    organisation.save(update_fields=["status", "verified_by", "verified_at", "updated_at"])

    record_audit_event(
        action="verify_organisation",
        model_name="b2b.Organisation",
        object_id=str(organisation.id),
        actor=staff_user,
        old_values={"status": old_status},
        new_values={"status": status},
    )
    return organisation


def get_user_membership(
    *, user: Any, organisation_id: str | None = None
) -> OrganisationMembership | None:
    if user is None or not getattr(user, "is_authenticated", False):
        return None
    qs = OrganisationMembership.objects.select_related("organisation").filter(
        user_id=user.pk,
        is_active=True,
    )
    if organisation_id is not None:
        qs = qs.filter(organisation_id=organisation_id)
    return qs.first()


def get_user_verified_organisation(user_id: int | None) -> Organisation | None:
    if not user_id:
        return None
    membership = (
        OrganisationMembership.objects.select_related("organisation")
        .filter(
            user_id=user_id,
            is_active=True,
            organisation__status=Organisation.STATUS_VERIFIED,
        )
        .first()
    )
    return membership.organisation if membership else None


def assert_organisation_access(*, organisation_id: str, user: Any) -> Organisation:
    if user is None or not getattr(user, "is_authenticated", False):
        raise PermissionError("Authentication required.")
    org = Organisation.objects.get(id=organisation_id)
    if has_permission(user, "accounts.manage_order"):
        return org
    membership = get_user_membership(user=user, organisation_id=organisation_id)
    if membership is None:
        raise PermissionError("You do not belong to this organisation.")
    return org


@transaction.atomic
def add_organisation_member(
    *,
    organisation: Organisation,
    actor: Any,
    target_user_id: int,
    role: str,
    spending_limit_inr: Decimal | None = None,
) -> OrganisationMembership:
    # Members see each other's orders and email, and the person added is not asked. A company
    # admin could therefore read any customer's orders by trying user numbers (docs/SECURITY.md,
    # S-A5-01). Until people can accept an invitation, staff add members after checking.
    if not has_permission(actor, "accounts.manage_order"):
        raise PermissionError("Please contact us to add a member to your company account.")

    membership, _ = OrganisationMembership.objects.update_or_create(
        organisation=organisation,
        user_id=target_user_id,
        defaults={
            "role": role,
            "spending_limit_inr": spending_limit_inr,
            "is_active": True,
        },
    )
    record_audit_event(
        action="add_member",
        model_name="b2b.OrganisationMembership",
        object_id=str(membership.pk),
        actor=actor,
        new_values={
            "organisation_id": str(organisation.id),
            "user_id": target_user_id,
            "role": role,
        },
    )
    return membership


def get_effective_unit_price(
    *,
    variant_id: int,
    quantity: int,
    base_price_inr: Decimal,
    user_id: int | None = None,
) -> Decimal:
    """Apply bulk price tiers and verified organisation negotiated prices cleanly."""
    return get_effective_unit_prices({variant_id: (quantity, base_price_inr)}, user_id=user_id)[
        variant_id
    ]


def get_effective_unit_prices(
    lines: dict[int, tuple[int, Decimal]], *, user_id: int | None = None
) -> dict[int, Decimal]:
    """The lowest of base price, bulk tier and negotiated price for each line of a cart.

    ``lines``: variant id -> (quantity, base price). Asks the database once, not once per line.
    """
    best = {variant_id: base for variant_id, (_, base) in lines.items()}
    if not lines:
        return best

    offers = list(
        BulkPriceTier.objects.filter(variant_id__in=lines, is_active=True)
        .order_by()
        .values_list("variant_id", "min_quantity", "unit_price_inr")
    )
    org = get_user_verified_organisation(user_id)
    if org is not None:
        offers += OrganisationPriceListItem.objects.filter(
            organisation=org, variant_id__in=lines, is_active=True
        ).values_list("variant_id", "min_quantity", "negotiated_unit_price_inr")
    for variant_id, min_quantity, price in offers:
        if min_quantity <= lines[variant_id][0]:
            best[variant_id] = min(best[variant_id], price)
    return best


def get_organisation_price_list(
    *, organisation_id: str, user: Any
) -> list[OrganisationPriceListItem]:
    org = assert_organisation_access(organisation_id=organisation_id, user=user)
    if org.status != Organisation.STATUS_VERIFIED and not has_permission(
        user, "accounts.manage_order"
    ):
        return []
    return list(
        OrganisationPriceListItem.objects.filter(organisation=org, is_active=True).order_by(
            "variant_id", "min_quantity"
        )
    )


def get_organisation_orders(*, organisation_id: str, user: Any) -> list[dict[str, Any]]:
    org = assert_organisation_access(organisation_id=organisation_id, user=user)
    member_ids = list(
        OrganisationMembership.objects.filter(organisation=org, is_active=True).values_list(
            "user_id", flat=True
        )
    )
    return list_orders_for_user_ids(member_ids)


def _assert_verified_org_member(
    *,
    organisation_id: str,
    user: Any,
    roles: tuple[str, ...] | None = None,
) -> tuple[Organisation, OrganisationMembership]:
    if user is None or not getattr(user, "is_authenticated", False):
        raise PermissionError("Authentication required.")
    org = Organisation.objects.get(id=organisation_id)
    membership = get_user_membership(user=user, organisation_id=organisation_id)
    if membership is None:
        raise PermissionError("You do not belong to this organisation.")
    if org.status != Organisation.STATUS_VERIFIED:
        raise ValidationError(
            "Organisation must be verified before submitting RFQs or Purchase Orders."
        )
    if roles is not None and membership.role not in roles:
        raise PermissionError(
            f"This action requires one of roles: {', '.join(roles)}."
        )
    return org, membership


@transaction.atomic
def submit_rfq(
    *,
    organisation_id: str,
    user: Any,
    title: str,
    lines: list[dict[str, Any]],
    notes: str = "",
) -> RequestForQuote:
    org, _ = _assert_verified_org_member(organisation_id=organisation_id, user=user)
    if not lines:
        raise ValidationError("RFQ must include at least one line item.")

    rfq = RequestForQuote.objects.create(
        organisation=org,
        requested_by=user,
        title=title.strip(),
        notes=notes.strip(),
        status=RequestForQuote.STATUS_SUBMITTED,
    )
    for item in lines:
        qty = int(item["quantity"])
        if qty <= 0:
            raise ValidationError("Line item quantity must be greater than zero.")
        target_price = item.get("target_unit_price_inr")
        RFQLineItem.objects.create(
            rfq=rfq,
            variant_id=item.get("variant_id"),
            description=str(item["description"]).strip(),
            quantity=qty,
            target_unit_price_inr=(
                Decimal(str(target_price)) if target_price is not None else None
            ),
            notes=str(item.get("notes", "")).strip(),
        )

    record_audit_event(
        action="submit_rfq",
        model_name="b2b.RequestForQuote",
        object_id=str(rfq.id),
        actor=user,
        new_values={"rfq_number": rfq.rfq_number, "organisation_id": str(org.id)},
    )
    return rfq


def list_organisation_rfqs(*, organisation_id: str, user: Any) -> list[RequestForQuote]:
    org = assert_organisation_access(organisation_id=organisation_id, user=user)
    return list(
        RequestForQuote.objects.filter(organisation=org).prefetch_related(
            "lines", "attachments", "messages"
        )
    )


@transaction.atomic
def add_rfq_attachment(
    *,
    rfq: RequestForQuote,
    user: Any,
    file_name: str,
    storage_key: str,
) -> RFQAttachment:
    assert_organisation_access(organisation_id=str(rfq.organisation_id), user=user)
    att = RFQAttachment.objects.create(
        rfq=rfq,
        file_name=file_name.strip()[:255],
        storage_key=storage_key.strip()[:255],
        uploaded_by=user,
    )
    record_audit_event(
        action="add_rfq_attachment",
        model_name="b2b.RFQAttachment",
        object_id=str(att.pk),
        actor=user,
        new_values={"rfq_id": str(rfq.id), "file_name": att.file_name},
    )
    return att


@transaction.atomic
def post_rfq_message(*, rfq: RequestForQuote, user: Any, body: str) -> RFQMessage:
    assert_organisation_access(organisation_id=str(rfq.organisation_id), user=user)
    text = body.strip()
    if not text:
        raise ValidationError("Message body cannot be empty.")
    is_staff = has_permission(user, "accounts.manage_order")
    msg = RFQMessage.objects.create(
        rfq=rfq,
        sender=user,
        is_staff=is_staff,
        body=text,
    )
    record_audit_event(
        action="post_rfq_message",
        model_name="b2b.RFQMessage",
        object_id=str(msg.pk),
        actor=user,
        new_values={"rfq_id": str(rfq.id), "is_staff": is_staff},
    )
    return msg


@transaction.atomic
def quote_rfq(
    *,
    rfq: RequestForQuote,
    staff_user: Any,
    line_quotes: list[dict[str, Any]],
    valid_until: datetime | None = None,
    notes: str = "",
) -> RequestForQuote:
    if rfq.status not in (RequestForQuote.STATUS_SUBMITTED, RequestForQuote.STATUS_QUOTED):
        raise ValidationError(f"Cannot quote RFQ in status '{rfq.status}'.")

    quotes_by_line = {
        int(q["line_id"]): Decimal(str(q["quoted_unit_price_inr"])) for q in line_quotes
    }
    lines = list(rfq.lines.all())
    if not lines:
        raise ValidationError("RFQ has no line items to quote.")

    total = Decimal("0.00")
    for line in lines:
        if line.pk in quotes_by_line:
            unit_price = quotes_by_line[line.pk]
            if unit_price < Decimal("0.00"):
                raise ValidationError("Quoted unit price cannot be negative.")
            line.quoted_unit_price_inr = unit_price
            line.save(update_fields=["quoted_unit_price_inr"])
        if line.quoted_unit_price_inr is None:
            raise ValidationError(f"Missing quoted price for line {line.pk}.")
        total += line.quoted_unit_price_inr * line.quantity

    rfq.quoted_total_inr = total
    rfq.valid_until = valid_until or (timezone.now() + timedelta(days=14))
    rfq.quoted_by = staff_user
    rfq.quoted_at = timezone.now()
    rfq.status = RequestForQuote.STATUS_QUOTED
    if notes:
        rfq.notes = notes.strip()
    rfq.save(
        update_fields=[
            "quoted_total_inr",
            "valid_until",
            "quoted_by",
            "quoted_at",
            "status",
            "notes",
            "updated_at",
        ]
    )

    record_audit_event(
        action="quote_rfq",
        model_name="b2b.RequestForQuote",
        object_id=str(rfq.id),
        actor=staff_user,
        new_values={"quoted_total_inr": str(total), "status": rfq.status},
    )
    return rfq


def respond_to_rfq(*, rfq: RequestForQuote, user: Any, accept: bool) -> RequestForQuote:
    _assert_verified_org_member(
        organisation_id=str(rfq.organisation_id),
        user=user,
        roles=(OrganisationMembership.ROLE_APPROVER, OrganisationMembership.ROLE_ADMIN),
    )
    if rfq.status != RequestForQuote.STATUS_QUOTED:
        raise ValidationError(f"RFQ must be in 'quoted' status (current: '{rfq.status}').")

    if rfq.valid_until is not None and rfq.valid_until < timezone.now():
        rfq.status = RequestForQuote.STATUS_EXPIRED
        rfq.save(update_fields=["status", "updated_at"])
        raise ValidationError("This quote has expired.")

    with transaction.atomic():
        if accept:
            rfq.status = RequestForQuote.STATUS_ACCEPTED
            rfq.accepted_by = user
            rfq.accepted_at = timezone.now()
            action = "accept_rfq"
        else:
            rfq.status = RequestForQuote.STATUS_REJECTED
            action = "reject_rfq"

        rfq.save(update_fields=["status", "accepted_by", "accepted_at", "updated_at"])
        record_audit_event(
            action=action,
            model_name="b2b.RequestForQuote",
            object_id=str(rfq.id),
            actor=user,
            new_values={"status": rfq.status},
        )
        if accept:
            emit(
                EventType.QUOTE_ACCEPTED,
                rfq,
                {"quote_number": rfq.rfq_number, "total_inr": rfq.quoted_total_inr},
                actor=user,
            )
    return rfq


@transaction.atomic
def set_organisation_credit_terms(
    *,
    organisation: Organisation,
    enabled: bool,
    staff_user: Any,
) -> Organisation:
    old_val = organisation.credit_terms_enabled
    organisation.credit_terms_enabled = enabled
    organisation.save(update_fields=["credit_terms_enabled", "updated_at"])
    record_audit_event(
        action="update_credit_terms",
        model_name="b2b.Organisation",
        object_id=str(organisation.id),
        actor=staff_user,
        old_values={"credit_terms_enabled": old_val},
        new_values={"credit_terms_enabled": enabled},
    )
    return organisation


@transaction.atomic
def create_purchase_order(
    *,
    organisation_id: str,
    user: Any,
    po_number: str,
    payment_terms: str = PurchaseOrder.TERMS_PREPAID,
    rfq_id: str | None = None,
    lines: list[dict[str, Any]] | None = None,
    document_name: str = "",
    document_key: str = "",
    notes: str = "",
) -> PurchaseOrder:
    org, membership = _assert_verified_org_member(organisation_id=organisation_id, user=user)
    if payment_terms != PurchaseOrder.TERMS_PREPAID and not org.credit_terms_enabled:
        raise ValidationError("Credit payment terms are not enabled for this organisation.")
    normalized_po = po_number.strip()
    if not normalized_po:
        raise ValidationError("PO number is required.")
    if PurchaseOrder.objects.filter(organisation=org, po_number=normalized_po).exists():
        raise ValidationError(
            "A Purchase Order with this PO number already exists for your organisation."
        )

    rfq: RequestForQuote | None = None
    resolved_lines: list[dict[str, Any]] = []
    if rfq_id is not None:
        rfq = RequestForQuote.objects.prefetch_related("lines").get(id=rfq_id, organisation=org)
        if rfq.status != RequestForQuote.STATUS_ACCEPTED:
            raise ValidationError("Only an accepted RFQ can be converted into a Purchase Order.")
        for rline in rfq.lines.all():
            if rline.quoted_unit_price_inr is None:
                raise ValidationError("RFQ line is missing a quoted unit price.")
            resolved_lines.append(
                {
                    "variant_id": rline.variant_id,
                    "description": rline.description,
                    "quantity": rline.quantity,
                    "unit_price_inr": rline.quoted_unit_price_inr,
                }
            )
    elif lines:
        resolved_lines = lines
    else:
        raise ValidationError(
            "Purchase Order must reference an accepted RFQ or include line items."
        )

    po = PurchaseOrder.objects.create(
        organisation=org,
        po_number=normalized_po,
        rfq=rfq,
        created_by=user,
        payment_terms=payment_terms,
        status=PurchaseOrder.STATUS_PENDING_APPROVAL,
        document_name=document_name.strip()[:255],
        document_key=document_key.strip()[:255],
        notes=notes.strip(),
    )

    total = Decimal("0.00")
    for item in resolved_lines:
        qty = int(item["quantity"])
        unit_price = Decimal(str(item["unit_price_inr"]))
        if qty <= 0 or unit_price < Decimal("0.00"):
            raise ValidationError("Invalid line quantity or unit price.")
        line_total = unit_price * qty
        PurchaseOrderLineItem.objects.create(
            purchase_order=po,
            variant_id=item.get("variant_id"),
            description=str(item["description"]).strip(),
            quantity=qty,
            unit_price_inr=unit_price,
            line_total_inr=line_total,
        )
        total += line_total

    po.total_inr = total
    if (
        membership.spending_limit_inr is not None
        and total <= membership.spending_limit_inr
    ):
        po.status = PurchaseOrder.STATUS_APPROVED
        po.approved_by = user
        po.approved_at = timezone.now()
    po.save(update_fields=["total_inr", "status", "approved_by", "approved_at", "updated_at"])

    record_audit_event(
        action="create_po",
        model_name="b2b.PurchaseOrder",
        object_id=str(po.id),
        actor=user,
        new_values={
            "po_number": po.po_number,
            "total_inr": str(total),
            "organisation_id": str(org.id),
        },
    )
    return po


def list_organisation_purchase_orders(*, organisation_id: str, user: Any) -> list[PurchaseOrder]:
    org = assert_organisation_access(organisation_id=organisation_id, user=user)
    return list(PurchaseOrder.objects.filter(organisation=org).prefetch_related("lines"))


@transaction.atomic
def approve_purchase_order(
    *,
    po: PurchaseOrder,
    user: Any,
    approve: bool,
    rejection_reason: str = "",
) -> PurchaseOrder:
    _assert_verified_org_member(
        organisation_id=str(po.organisation_id),
        user=user,
        roles=(OrganisationMembership.ROLE_APPROVER, OrganisationMembership.ROLE_ADMIN),
    )
    po = PurchaseOrder.objects.select_for_update().get(pk=po.pk)
    if po.status != PurchaseOrder.STATUS_PENDING_APPROVAL:
        raise ValidationError(f"Purchase Order is not pending approval (status: '{po.status}').")

    if approve:
        po.status = PurchaseOrder.STATUS_APPROVED
        po.approved_by = user
        po.approved_at = timezone.now()
        action = "approve_po"
    else:
        po.status = PurchaseOrder.STATUS_REJECTED
        po.rejected_by = user
        po.rejection_reason = rejection_reason[:255]
        action = "reject_po"

    po.save(
        update_fields=[
            "status",
            "approved_by",
            "approved_at",
            "rejected_by",
            "rejection_reason",
            "updated_at",
        ]
    )
    record_audit_event(
        action=action,
        model_name="b2b.PurchaseOrder",
        object_id=str(po.id),
        actor=user,
        new_values={"status": po.status, "rejection_reason": po.rejection_reason},
    )
    return po


def _assert_prices_agreed(po: PurchaseOrder) -> None:
    """Refuse prices the shop never agreed to: the buyer types the prices of a purchase order.

    Agreed means quoted by staff (RFQ), or not below what the catalogue charges this buyer.
    """
    if po.rfq_id is not None:
        return
    lines = list(po.lines.all())
    variants = get_variants_by_ids([int(line.variant_id) for line in lines if line.variant_id])
    for line in lines:
        variant = variants.get(int(line.variant_id)) if line.variant_id else None
        if (
            variant is None
            or not variant["is_active"]
            or line.unit_price_inr
            < get_effective_unit_price(
                variant_id=variant["id"],
                quantity=line.quantity,
                base_price_inr=variant["price_inr"],
                user_id=po.created_by_id,
            )
        ):
            raise ValidationError(
                f"The price of '{line.description}' is not confirmed yet. "
                "Request a quote, or ask us to place this order for you."
            )


@transaction.atomic
def convert_purchase_order_to_order(
    *,
    po: PurchaseOrder,
    actor: Any,
    shipping_address: dict[str, str] | None = None,
) -> tuple[PurchaseOrder, Order]:
    if not has_permission(actor, "accounts.manage_order"):
        _assert_verified_org_member(
            organisation_id=str(po.organisation_id),
            user=actor,
            roles=(OrganisationMembership.ROLE_APPROVER, OrganisationMembership.ROLE_ADMIN),
        )

    po = PurchaseOrder.objects.select_related("organisation", "created_by").select_for_update().get(
        pk=po.pk
    )
    if po.status != PurchaseOrder.STATUS_APPROVED:
        raise ValidationError("Only an approved Purchase Order can be converted to an Order.")
    if po.order_id is not None:
        raise ValidationError("Purchase Order has already been converted to an Order.")
    if not has_permission(actor, "accounts.manage_order"):
        _assert_prices_agreed(po)

    free_text_rate = Decimal("18.00") if charges_gst() else Decimal("0.00")
    po_lines = list(po.lines.all())
    variant_ids = [int(line.variant_id) for line in po_lines if line.variant_id]
    variants_map = get_variants_by_ids(variant_ids) if variant_ids else {}

    addr = shipping_address or {}
    org = po.organisation
    phone = str(addr.get("phone") or getattr(po.created_by, "phone", "") or "").strip()
    if not phone:
        raise ValidationError(
            "The courier needs a phone number: add one to the delivery address, or to the account "
            "of the person who made this Purchase Order."
        )
    state = addr.get("state", org.state)
    gst_rates = {
        line.pk: Decimal(str(variants_map[int(line.variant_id)]["gst_rate"]))
        if line.variant_id and int(line.variant_id) in variants_map
        else free_text_rate
        for line in po_lines
    }
    # The same calculation as the checkout and the invoice, so that all three agree.
    tax = calculate_gst_for_lines(
        lines=[
            TaxLineInput(
                variant_id=int(line.variant_id or 0),
                line_total_inr=line.line_total_inr,
                discount_inr=Decimal("0.00"),
                gst_rate=gst_rates[line.pk],
            )
            for line in po_lines
        ],
        seller_state=get_default_seller().state_code,
        buyer_state=state,
    )

    order = Order.objects.create(
        user_id=po.created_by_id,
        customer_email=getattr(po.created_by, "email", "") or "b2b@avn-nexora.local",
        subtotal_inr=po.total_inr,
        tax_inr=tax.total_tax_inr,
        total_inr=po.total_inr + tax.total_tax_inr,
    )

    OrderAddress.objects.create(
        order=order,
        recipient_name=addr.get("recipient_name", org.legal_name),
        phone=phone,
        line1=addr.get("line1", org.address_line1),
        line2=addr.get("line2", org.address_line2),
        city=addr.get("city", org.city),
        state=state,
        pin_code=addr.get("pin_code", org.pin_code),
    )

    for line in po_lines:
        variant = variants_map.get(int(line.variant_id)) if line.variant_id else None
        OrderLine.objects.create(
            order=order,
            # Free-text PO lines have no catalogue variant: NULL, not a 0 sentinel.
            variant_id=int(line.variant_id) if line.variant_id else None,
            sku=variant["sku"] if variant else "CUSTOM-PO",
            name=(variant["product_name"] if variant else line.description)[:200],
            variant_title=(variant["title"] if variant else "Custom / B2B")[:150],
            quantity=line.quantity,
            unit_price_inr=line.unit_price_inr,
            gst_rate=gst_rates[line.pk],
            hsn_code=variant["hsn_code"] if variant else CUSTOM_PRINT_HSN,
            line_total_inr=line.line_total_inr,
        )

    # Stock is taken as at the checkout, in one order of variants so that two conversions cannot
    # block each other. Free-text lines have none. Cancelling the order puts it back.
    for line in sorted((ln for ln in po_lines if ln.variant_id), key=lambda ln: ln.variant_id or 0):
        try:
            commit_reservation(
                owner_key=f"po:{po.pk}",
                variant_id=int(line.variant_id or 0),
                quantity=line.quantity,
                reference_id=order.order_number,
            )
        except ValidationError as exc:
            raise ValidationError(
                f"Not enough stock for {line.quantity} x {line.description}."
            ) from exc

    OrderStatusHistory.objects.create(
        order=order,
        from_status="",
        to_status=order.status,
        actor_id=getattr(actor, "pk", None),
        actor_email=getattr(actor, "email", ""),
        reason=f"Converted from PO {po.po_number}",
    )

    po.status = PurchaseOrder.STATUS_CONVERTED
    po.order_id = order.pk
    po.save(update_fields=["status", "order_id", "updated_at"])

    record_audit_event(
        action="convert_po_to_order",
        model_name="b2b.PurchaseOrder",
        object_id=str(po.id),
        actor=actor,
        new_values={
            "order_id": order.pk,
            "order_number": order.order_number,
            "channel": order.channel.code,
        },
    )
    emit_order_placed(order, actor=actor)
    return po, order


def get_company_order_terms(order_ids: list[int]) -> dict[int, str]:
    """Payment terms of the orders that were made from a purchase order; others are left out."""
    rows = PurchaseOrder.objects.filter(order_id__in=order_ids)
    return {int(pk): terms for pk, terms in rows.values_list("order_id", "payment_terms")}


def is_credit_order(order_id: int) -> bool:
    """A company order that may be shipped before it is paid."""
    terms = get_company_order_terms([order_id]).get(order_id)
    return terms is not None and terms != PurchaseOrder.TERMS_PREPAID


def company_order_ids(*, on_credit: bool) -> QuerySet[Any, Any]:
    """Ids of company orders, as a subquery for lists."""
    orders = PurchaseOrder.objects.filter(order_id__isnull=False)
    prepaid = {"payment_terms": PurchaseOrder.TERMS_PREPAID}
    orders = orders.exclude(**prepaid) if on_credit else orders.filter(**prepaid)
    return orders.values("order_id")


def get_company_gstin_for_order(order_id: int) -> str:
    gstin = PurchaseOrder.objects.filter(order_id=order_id).values_list(
        "organisation__gstin", flat=True
    )
    return gstin.first() or ""


def _assert_invoice_may_be_issued(order: Order) -> None:
    """A prepaid order gets its first invoice once it is paid, a cancelled one never (PROD-054)."""
    from payments.services import paid_order_ids

    if get_invoices_for_order_ids([order.pk]):
        return
    if order.status == Order.STATUS_CANCELLED:
        raise ValidationError("The order is cancelled, so it gets no invoice.")
    if not is_credit_order(order.pk) and not paid_order_ids().filter(order_id=order.pk).exists():
        raise ValidationError("The invoice is ready once the order is paid.")


def issue_b2b_invoice(*, organisation_id: str, order_id: int, user: Any) -> dict[str, Any]:
    org = assert_organisation_access(organisation_id=organisation_id, user=user)
    member_ids = set(
        OrganisationMembership.objects.filter(organisation=org, is_active=True).values_list(
            "user_id", flat=True
        )
    )
    order = Order.objects.get(pk=order_id)
    if order.user_id not in member_ids:
        raise PermissionError("Order does not belong to this organisation.")
    _assert_invoice_may_be_issued(order)
    inv = issue_invoice_for_order(order_id=order_id, buyer_gstin=org.gstin)
    return {
        "invoice_number": inv.invoice_number,
        "financial_year": inv.financial_year,
        "order_id": inv.order_id,
        "buyer_gstin": inv.buyer_gstin,
        "total_inr": str(inv.total_inr),
    }


def get_organisation_statement(*, organisation_id: str, user: Any) -> list[dict[str, Any]]:
    orders = get_organisation_orders(organisation_id=organisation_id, user=user)
    order_ids = [int(o["id"]) for o in orders]
    invoices = get_invoices_for_order_ids(order_ids)
    inv_by_order = {int(inv["order_id"]): inv for inv in invoices}
    rows: list[dict[str, Any]] = []
    for o in orders:
        oid = int(o["id"])
        inv = inv_by_order.get(oid)
        rows.append(
            {
                "order_id": oid,
                "order_number": o["order_number"],
                "status": o["status"],
                "order_total_inr": o["total_inr"],
                "invoice_number": inv["invoice_number"] if inv else None,
                "buyer_gstin": inv["buyer_gstin"] if inv else None,
                "invoice_total_inr": str(inv["total_inr"]) if inv else None,
                "created_at": o["created_at"],
            }
        )
    return rows


def export_organisation_statement_csv(*, organisation_id: str, user: Any) -> str:
    rows = get_organisation_statement(organisation_id=organisation_id, user=user)
    out = io.StringIO()
    writer = csv.writer(out)
    writer.writerow(
        [
            "order_number",
            "status",
            "order_total_inr",
            "invoice_number",
            "buyer_gstin",
            "invoice_total_inr",
            "created_at",
        ]
    )
    for row in rows:
        writer.writerow(
            [
                row["order_number"],
                row["status"],
                row["order_total_inr"],
                row["invoice_number"] or "",
                row["buyer_gstin"] or "",
                row["invoice_total_inr"] or "",
                row["created_at"],
            ]
        )
    return out.getvalue()


@transaction.atomic
def create_enterprise_enquiry(*, data: dict[str, Any]) -> EnterpriseEnquiry:
    enquiry = EnterpriseEnquiry.objects.create(
        company_name=str(data["company_name"]).strip(),
        contact_name=str(data["contact_name"]).strip(),
        email=str(data["email"]).strip().lower(),
        phone=str(data.get("phone", "")).strip(),
        enquiry_type=str(data.get("enquiry_type", EnterpriseEnquiry.TYPE_MANUFACTURING)),
        message=str(data["message"]).strip(),
        status=EnterpriseEnquiry.STATUS_NEW,
    )
    record_audit_event(
        action="create_enquiry",
        model_name="b2b.EnterpriseEnquiry",
        object_id=str(enquiry.id),
        actor=None,
        new_values={"company_name": enquiry.company_name, "enquiry_type": enquiry.enquiry_type},
    )
    return enquiry


@transaction.atomic
def assign_enterprise_enquiry(
    *,
    enquiry: EnterpriseEnquiry,
    staff_user: Any,
    assigned_to_id: int | None = None,
    status: str | None = None,
) -> EnterpriseEnquiry:
    old_status = enquiry.status
    if assigned_to_id is not None:
        enquiry.assigned_to_id = assigned_to_id
        if status is None and enquiry.status == EnterpriseEnquiry.STATUS_NEW:
            enquiry.status = EnterpriseEnquiry.STATUS_ASSIGNED
    if status is not None:
        valid_statuses = {c[0] for c in EnterpriseEnquiry.STATUS_CHOICES}
        if status not in valid_statuses:
            raise ValidationError("Invalid enquiry status.")
        enquiry.status = status
    enquiry.save(update_fields=["assigned_to", "status", "updated_at"])
    record_audit_event(
        action="assign_enquiry",
        model_name="b2b.EnterpriseEnquiry",
        object_id=str(enquiry.id),
        actor=staff_user,
        old_values={"status": old_status},
        new_values={"status": enquiry.status, "assigned_to_id": enquiry.assigned_to_id},
    )
    return enquiry


def get_b2b_cockpit_report(*, actor: Any) -> dict[str, Any]:
    orgs_by_status = {
        row["status"]: row["count"]
        for row in Organisation.objects.values("status").annotate(count=Count("id"))
    }
    rfqs_by_status = {
        row["status"]: row["count"]
        for row in RequestForQuote.objects.values("status").annotate(count=Count("id"))
    }
    pos_by_status = {
        row["status"]: {
            "count": row["count"],
            "total_inr": str(row["total"] or Decimal("0.00")),
        }
        for row in PurchaseOrder.objects.values("status").annotate(
            count=Count("id"), total=Sum("total_inr")
        )
    }
    enquiries_by_status = {
        row["status"]: row["count"]
        for row in EnterpriseEnquiry.objects.values("status").annotate(count=Count("id"))
    }
    report = {
        "organisations_total": Organisation.objects.count(),
        "organisations_by_status": orgs_by_status,
        "rfqs_total": RequestForQuote.objects.count(),
        "rfqs_by_status": rfqs_by_status,
        "purchase_orders_total": PurchaseOrder.objects.count(),
        "purchase_orders_by_status": pos_by_status,
        "enquiries_total": EnterpriseEnquiry.objects.count(),
        "enquiries_by_status": enquiries_by_status,
    }
    record_audit_event(  # transaction-ok: the only write
        action="view_b2b_report",
        model_name="b2b.Organisation",
        object_id="report",
        actor=actor,
        new_values={"organisations_total": report["organisations_total"]},
    )
    return report
