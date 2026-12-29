from __future__ import annotations

from django.core.exceptions import ValidationError as DjangoValidationError
from django.http import HttpResponse
from django.shortcuts import get_object_or_404
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.rbac import RBACPermission
from b2b.models import (
    BulkPriceTier,
    EnterpriseEnquiry,
    Organisation,
    OrganisationPriceListItem,
    PurchaseOrder,
    RequestForQuote,
)
from b2b.serializers import (
    AddMemberSerializer,
    BulkPriceTierSerializer,
    CreateEnterpriseEnquirySerializer,
    CreatePurchaseOrderSerializer,
    EnterpriseEnquirySerializer,
    MyOrganisationSerializer,
    OrganisationMembershipSerializer,
    OrganisationPriceListItemSerializer,
    OrganisationSerializer,
    PurchaseOrderSerializer,
    QuoteRFQSerializer,
    RegisterOrganisationSerializer,
    RequestForQuoteSerializer,
    RFQAttachmentSerializer,
    RFQMessageSerializer,
    SubmitRFQSerializer,
)
from b2b.services import (
    add_organisation_member,
    add_rfq_attachment,
    approve_purchase_order,
    assert_organisation_access,
    assign_enterprise_enquiry,
    convert_purchase_order_to_order,
    create_enterprise_enquiry,
    create_purchase_order,
    export_organisation_statement_csv,
    get_b2b_cockpit_report,
    get_organisation_orders,
    get_organisation_price_list,
    get_organisation_statement,
    get_user_membership,
    issue_b2b_invoice,
    list_organisation_purchase_orders,
    list_organisation_rfqs,
    post_rfq_message,
    quote_rfq,
    register_organisation,
    respond_to_rfq,
    set_organisation_credit_terms,
    submit_rfq,
    verify_organisation,
)
from common.ordering import refuse_while_paused


class RegisterOrganisationView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(request=RegisterOrganisationSerializer, responses={201: OrganisationSerializer})
    def post(self, request: Request) -> Response:
        serializer = RegisterOrganisationSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            org = register_organisation(user=request.user, data=serializer.validated_data)
        except DjangoValidationError as exc:
            return Response({"detail": exc.message}, status=status.HTTP_400_BAD_REQUEST)
        return Response(OrganisationSerializer(org).data, status=status.HTTP_201_CREATED)


class MyOrganisationView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(responses=MyOrganisationSerializer)
    def get(self, request: Request) -> Response:
        mem = get_user_membership(user=request.user)
        if mem is None:
            return Response({"organisation": None, "membership": None}, status=status.HTTP_200_OK)
        return Response(
            {
                "organisation": OrganisationSerializer(mem.organisation).data,
                "membership": OrganisationMembershipSerializer(mem).data,
            },
            status=status.HTTP_200_OK,
        )


class OrganisationPriceListView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(responses=OrganisationPriceListItemSerializer(many=True))
    def get(self, request: Request, org_id: str) -> Response:
        get_object_or_404(Organisation, id=org_id)
        try:
            items = get_organisation_price_list(organisation_id=org_id, user=request.user)
        except PermissionError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_403_FORBIDDEN)
        return Response(
            OrganisationPriceListItemSerializer(items, many=True).data,
            status=status.HTTP_200_OK,
        )


class OrganisationOrdersView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(responses=OpenApiTypes.OBJECT)
    def get(self, request: Request, org_id: str) -> Response:
        get_object_or_404(Organisation, id=org_id)
        try:
            orders = get_organisation_orders(organisation_id=org_id, user=request.user)
        except PermissionError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_403_FORBIDDEN)
        return Response(orders, status=status.HTTP_200_OK)


class OrganisationMemberAddView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(request=AddMemberSerializer, responses={201: OrganisationMembershipSerializer})
    def post(self, request: Request, org_id: str) -> Response:
        org = get_object_or_404(Organisation, id=org_id)
        serializer = AddMemberSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            mem = add_organisation_member(
                organisation=org,
                actor=request.user,
                target_user_id=serializer.validated_data["user_id"],
                role=serializer.validated_data["role"],
                spending_limit_inr=serializer.validated_data.get("spending_limit_inr"),
            )
        except PermissionError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_403_FORBIDDEN)
        return Response(OrganisationMembershipSerializer(mem).data, status=status.HTTP_201_CREATED)


class AdminVerifyOrganisationView(APIView):
    permission_classes = [RBACPermission]
    required_permission = "accounts.manage_order"

    @extend_schema(request=OpenApiTypes.OBJECT, responses=OrganisationSerializer)
    def post(self, request: Request, org_id: str) -> Response:
        org = get_object_or_404(Organisation, id=org_id)
        new_status = str(request.data.get("status", Organisation.STATUS_VERIFIED))
        try:
            updated = verify_organisation(
                organisation=org,
                status=new_status,
                staff_user=request.user,
            )
        except DjangoValidationError as exc:
            return Response({"detail": exc.message}, status=status.HTTP_400_BAD_REQUEST)
        return Response(OrganisationSerializer(updated).data, status=status.HTTP_200_OK)


class AdminOrganisationPriceListView(APIView):
    permission_classes = [RBACPermission]
    required_permission = "accounts.manage_order"

    @extend_schema(
        request=OrganisationPriceListItemSerializer,
        responses={201: OrganisationPriceListItemSerializer},
    )
    def post(self, request: Request, org_id: str) -> Response:
        org = get_object_or_404(Organisation, id=org_id)
        serializer = OrganisationPriceListItemSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        item, _ = OrganisationPriceListItem.objects.update_or_create(
            organisation=org,
            variant_id=serializer.validated_data["variant_id"],
            min_quantity=serializer.validated_data.get("min_quantity", 1),
            defaults={
                "negotiated_unit_price_inr": serializer.validated_data["negotiated_unit_price_inr"],
                "is_active": serializer.validated_data.get("is_active", True),
            },
        )
        return Response(
            OrganisationPriceListItemSerializer(item).data,
            status=status.HTTP_201_CREATED,
        )


class AdminBulkPriceTierView(APIView):
    permission_classes = [RBACPermission]
    required_permission = "accounts.manage_order"

    @extend_schema(request=BulkPriceTierSerializer, responses={201: BulkPriceTierSerializer})
    def post(self, request: Request) -> Response:
        serializer = BulkPriceTierSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        tier, _ = BulkPriceTier.objects.update_or_create(
            variant_id=serializer.validated_data["variant_id"],
            min_quantity=serializer.validated_data["min_quantity"],
            defaults={
                "unit_price_inr": serializer.validated_data["unit_price_inr"],
                "is_active": serializer.validated_data.get("is_active", True),
            },
        )
        return Response(BulkPriceTierSerializer(tier).data, status=status.HTTP_201_CREATED)


class OrganisationRFQListCreateView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(responses=RequestForQuoteSerializer(many=True))
    def get(self, request: Request, org_id: str) -> Response:
        get_object_or_404(Organisation, id=org_id)
        try:
            rfqs = list_organisation_rfqs(organisation_id=org_id, user=request.user)
        except PermissionError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_403_FORBIDDEN)
        return Response(RequestForQuoteSerializer(rfqs, many=True).data, status=status.HTTP_200_OK)

    @extend_schema(request=SubmitRFQSerializer, responses={201: RequestForQuoteSerializer})
    def post(self, request: Request, org_id: str) -> Response:
        get_object_or_404(Organisation, id=org_id)
        serializer = SubmitRFQSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            rfq = submit_rfq(
                organisation_id=org_id,
                user=request.user,
                title=serializer.validated_data["title"],
                notes=serializer.validated_data.get("notes", ""),
                lines=serializer.validated_data["lines"],
            )
        except PermissionError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_403_FORBIDDEN)
        except DjangoValidationError as exc:
            return Response({"detail": exc.message}, status=status.HTTP_400_BAD_REQUEST)
        return Response(RequestForQuoteSerializer(rfq).data, status=status.HTTP_201_CREATED)


class AdminQuoteRFQView(APIView):
    permission_classes = [RBACPermission]
    required_permission = "accounts.manage_order"

    @extend_schema(request=QuoteRFQSerializer, responses=RequestForQuoteSerializer)
    def post(self, request: Request, rfq_id: str) -> Response:
        rfq = get_object_or_404(RequestForQuote, id=rfq_id)
        serializer = QuoteRFQSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            updated = quote_rfq(
                rfq=rfq,
                staff_user=request.user,
                line_quotes=serializer.validated_data["line_quotes"],
                valid_until=serializer.validated_data.get("valid_until"),
                notes=serializer.validated_data.get("notes", ""),
            )
        except DjangoValidationError as exc:
            return Response({"detail": exc.message}, status=status.HTTP_400_BAD_REQUEST)
        return Response(RequestForQuoteSerializer(updated).data, status=status.HTTP_200_OK)


class OrganisationRFQRespondView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(request=OpenApiTypes.OBJECT, responses=RequestForQuoteSerializer)
    def post(self, request: Request, org_id: str, rfq_id: str) -> Response:
        rfq = get_object_or_404(RequestForQuote, id=rfq_id, organisation_id=org_id)
        accept = bool(request.data.get("accept", True))
        try:
            updated = respond_to_rfq(rfq=rfq, user=request.user, accept=accept)
        except PermissionError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_403_FORBIDDEN)
        except DjangoValidationError as exc:
            return Response({"detail": exc.message}, status=status.HTTP_400_BAD_REQUEST)
        return Response(RequestForQuoteSerializer(updated).data, status=status.HTTP_200_OK)


class OrganisationPOListCreateView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(responses=PurchaseOrderSerializer(many=True))
    def get(self, request: Request, org_id: str) -> Response:
        get_object_or_404(Organisation, id=org_id)
        try:
            pos = list_organisation_purchase_orders(organisation_id=org_id, user=request.user)
        except PermissionError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_403_FORBIDDEN)
        return Response(PurchaseOrderSerializer(pos, many=True).data, status=status.HTTP_200_OK)

    @extend_schema(request=CreatePurchaseOrderSerializer, responses={201: PurchaseOrderSerializer})
    def post(self, request: Request, org_id: str) -> Response:
        get_object_or_404(Organisation, id=org_id)
        serializer = CreatePurchaseOrderSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            po = create_purchase_order(
                organisation_id=org_id,
                user=request.user,
                po_number=serializer.validated_data["po_number"],
                payment_terms=serializer.validated_data.get(
                    "payment_terms", PurchaseOrder.TERMS_PREPAID
                ),
                rfq_id=(
                    str(serializer.validated_data["rfq_id"])
                    if serializer.validated_data.get("rfq_id")
                    else None
                ),
                lines=serializer.validated_data.get("lines"),
                document_name=serializer.validated_data.get("document_name", ""),
                document_key=serializer.validated_data.get("document_key", ""),
                notes=serializer.validated_data.get("notes", ""),
            )
        except PermissionError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_403_FORBIDDEN)
        except DjangoValidationError as exc:
            return Response({"detail": exc.message}, status=status.HTTP_400_BAD_REQUEST)
        return Response(PurchaseOrderSerializer(po).data, status=status.HTTP_201_CREATED)


class OrganisationPOApproveView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(request=OpenApiTypes.OBJECT, responses=PurchaseOrderSerializer)
    def post(self, request: Request, org_id: str, po_id: str) -> Response:
        po = get_object_or_404(PurchaseOrder, id=po_id, organisation_id=org_id)
        approve = bool(request.data.get("approve", True))
        rejection_reason = str(request.data.get("rejection_reason", ""))
        try:
            updated = approve_purchase_order(
                po=po,
                user=request.user,
                approve=approve,
                rejection_reason=rejection_reason,
            )
        except PermissionError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_403_FORBIDDEN)
        except DjangoValidationError as exc:
            return Response({"detail": exc.message}, status=status.HTTP_400_BAD_REQUEST)
        return Response(PurchaseOrderSerializer(updated).data, status=status.HTTP_200_OK)


class OrganisationPOConvertView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(request=OpenApiTypes.OBJECT, responses=OpenApiTypes.OBJECT)
    def post(self, request: Request, org_id: str, po_id: str) -> Response:
        refuse_while_paused(request.user)
        po = get_object_or_404(PurchaseOrder, id=po_id, organisation_id=org_id)
        shipping_address = request.data.get("shipping_address")
        try:
            updated_po, order = convert_purchase_order_to_order(
                po=po,
                actor=request.user,
                shipping_address=shipping_address if isinstance(shipping_address, dict) else None,
            )
        except PermissionError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_403_FORBIDDEN)
        except DjangoValidationError as exc:
            return Response({"detail": exc.message}, status=status.HTTP_400_BAD_REQUEST)
        return Response(
            {
                "purchase_order": PurchaseOrderSerializer(updated_po).data,
                "order_id": order.pk,
                "order_number": order.order_number,
            },
            status=status.HTTP_200_OK,
        )


class AdminOrganisationCreditTermsView(APIView):
    permission_classes = [RBACPermission]
    required_permission = "accounts.manage_order"

    @extend_schema(request=OpenApiTypes.OBJECT, responses=OrganisationSerializer)
    def post(self, request: Request, org_id: str) -> Response:
        org = get_object_or_404(Organisation, id=org_id)
        enabled = bool(request.data.get("credit_terms_enabled", False))
        updated = set_organisation_credit_terms(
            organisation=org, enabled=enabled, staff_user=request.user
        )
        return Response(OrganisationSerializer(updated).data, status=status.HTTP_200_OK)


class OrganisationRFQAttachmentView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(request=OpenApiTypes.OBJECT, responses={201: RFQAttachmentSerializer})
    def post(self, request: Request, org_id: str, rfq_id: str) -> Response:
        rfq = get_object_or_404(RequestForQuote, id=rfq_id, organisation_id=org_id)
        file_name = str(request.data.get("file_name", "")).strip()
        storage_key = str(request.data.get("storage_key", "")).strip()
        if not file_name or not storage_key:
            return Response(
                {"detail": "file_name and storage_key are required."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        try:
            att = add_rfq_attachment(
                rfq=rfq, user=request.user, file_name=file_name, storage_key=storage_key
            )
        except PermissionError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_403_FORBIDDEN)
        return Response(RFQAttachmentSerializer(att).data, status=status.HTTP_201_CREATED)


class OrganisationRFQMessageView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(responses=RFQMessageSerializer(many=True))
    def get(self, request: Request, org_id: str, rfq_id: str) -> Response:
        rfq = get_object_or_404(RequestForQuote, id=rfq_id, organisation_id=org_id)
        try:
            assert_organisation_access(organisation_id=org_id, user=request.user)
        except PermissionError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_403_FORBIDDEN)
        return Response(
            RFQMessageSerializer(rfq.messages.all(), many=True).data,
            status=status.HTTP_200_OK,
        )

    @extend_schema(request=OpenApiTypes.OBJECT, responses={201: RFQMessageSerializer})
    def post(self, request: Request, org_id: str, rfq_id: str) -> Response:
        rfq = get_object_or_404(RequestForQuote, id=rfq_id, organisation_id=org_id)
        try:
            msg = post_rfq_message(
                rfq=rfq, user=request.user, body=str(request.data.get("body", ""))
            )
        except PermissionError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_403_FORBIDDEN)
        except DjangoValidationError as exc:
            return Response({"detail": exc.message}, status=status.HTTP_400_BAD_REQUEST)
        return Response(RFQMessageSerializer(msg).data, status=status.HTTP_201_CREATED)


class OrganisationOrderInvoiceView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(request=OpenApiTypes.OBJECT, responses={201: OpenApiTypes.OBJECT})
    def post(self, request: Request, org_id: str, order_id: int) -> Response:
        get_object_or_404(Organisation, id=org_id)
        try:
            inv = issue_b2b_invoice(organisation_id=org_id, order_id=order_id, user=request.user)
        except PermissionError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_403_FORBIDDEN)
        except DjangoValidationError as exc:
            return Response({"detail": exc.message}, status=status.HTTP_400_BAD_REQUEST)
        return Response(inv, status=status.HTTP_201_CREATED)


class OrganisationStatementView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(responses=OpenApiTypes.OBJECT)
    def get(self, request: Request, org_id: str) -> Response | HttpResponse:
        get_object_or_404(Organisation, id=org_id)
        try:
            if request.query_params.get("export") == "csv":
                csv_data = export_organisation_statement_csv(
                    organisation_id=org_id, user=request.user
                )
                resp = HttpResponse(csv_data, content_type="text/csv")
                resp["Content-Disposition"] = f'attachment; filename="statement-{org_id}.csv"'
                return resp
            rows = get_organisation_statement(organisation_id=org_id, user=request.user)
        except PermissionError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_403_FORBIDDEN)
        return Response(rows, status=status.HTTP_200_OK)


class EnterpriseEnquiryCreateView(APIView):
    permission_classes = [AllowAny]

    @extend_schema(
        request=CreateEnterpriseEnquirySerializer, responses={201: EnterpriseEnquirySerializer}
    )
    def post(self, request: Request) -> Response:
        serializer = CreateEnterpriseEnquirySerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        enquiry = create_enterprise_enquiry(data=serializer.validated_data)
        return Response(EnterpriseEnquirySerializer(enquiry).data, status=status.HTTP_201_CREATED)


class AdminEnterpriseEnquiryListView(APIView):
    permission_classes = [RBACPermission]
    required_permission = "accounts.manage_order"

    @extend_schema(responses=EnterpriseEnquirySerializer(many=True))
    def get(self, request: Request) -> Response:
        enquiries = EnterpriseEnquiry.objects.all()
        return Response(
            EnterpriseEnquirySerializer(enquiries, many=True).data,
            status=status.HTTP_200_OK,
        )


class AdminEnterpriseEnquiryAssignView(APIView):
    permission_classes = [RBACPermission]
    required_permission = "accounts.manage_order"

    @extend_schema(request=OpenApiTypes.OBJECT, responses=EnterpriseEnquirySerializer)
    def post(self, request: Request, enquiry_id: str) -> Response:
        enquiry = get_object_or_404(EnterpriseEnquiry, id=enquiry_id)
        assigned_to_id = request.data.get("assigned_to_id")
        new_status = request.data.get("status")
        try:
            updated = assign_enterprise_enquiry(
                enquiry=enquiry,
                staff_user=request.user,
                assigned_to_id=int(assigned_to_id) if assigned_to_id is not None else None,
                status=str(new_status) if new_status is not None else None,
            )
        except DjangoValidationError as exc:
            return Response({"detail": exc.message}, status=status.HTTP_400_BAD_REQUEST)
        return Response(EnterpriseEnquirySerializer(updated).data, status=status.HTTP_200_OK)


class AdminB2BReportView(APIView):
    permission_classes = [RBACPermission]
    required_permission = "accounts.manage_order"

    @extend_schema(responses=OpenApiTypes.OBJECT)
    def get(self, request: Request) -> Response:
        return Response(get_b2b_cockpit_report(actor=request.user), status=status.HTTP_200_OK)
