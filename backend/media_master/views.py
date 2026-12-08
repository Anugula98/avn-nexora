from __future__ import annotations

import uuid
from pathlib import Path

from django.conf import settings
from django.core.exceptions import ValidationError as DjangoValidationError
from django.shortcuts import get_object_or_404
from rest_framework import status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.rbac import RBACPermission
from media_master import services
from media_master.models import (
    BrandMedia,
    CategoryMedia,
    MediaAsset,
    MediaFolder,
    MediaTag,
    MediaTransformation,
    MediaUploadHistory,
    ProductMedia,
    VariantMedia,
)
from media_master.serializers import (
    BrandMediaSerializer,
    CategoryMediaSerializer,
    MediaAssetSerializer,
    MediaFolderSerializer,
    MediaTagSerializer,
    MediaTransformationSerializer,
    MediaUploadHistorySerializer,
    ProductMediaSerializer,
    VariantMediaSerializer,
)


class PublicVariantMediaResolveView(APIView):
    permission_classes = [AllowAny]

    def get(self, request: Request, variant_id: int) -> Response:
        preset = str(request.query_params.get("preset", "product-detail"))
        try:
            payload = services.resolve_variant_image(variant_id, transformation_code=preset)
        except DjangoValidationError as exc:
            return Response({"detail": exc.messages[0]}, status=status.HTTP_404_NOT_FOUND)
        return Response(payload)


class PublicMediaTransformationListView(APIView):
    permission_classes = [AllowAny]

    def get(self, request: Request) -> Response:
        qs = MediaTransformation.objects.filter(is_active=True)
        return Response(MediaTransformationSerializer(qs, many=True).data)


class CustomerPrivateMediaUploadView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request: Request) -> Response:
        upload = request.FILES.get("file")
        if upload is None:
            return Response(
                {"detail": "Multipart 'file' is required."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        raw_bytes = upload.read()
        try:
            ext = services.validate_upload_file(
                upload.name, len(raw_bytes), resource_type="raw", allow_customer_3d=True
            )
        except DjangoValidationError as exc:
            return Response({"detail": exc.messages[0]}, status=status.HTTP_400_BAD_REQUEST)

        private_dir = Path(settings.PRIVATE_STORAGE_ROOT) / "customer_uploads"
        private_dir.mkdir(parents=True, exist_ok=True)
        code = f"CUST-{uuid.uuid4().hex[:12].upper()}"
        target_path = private_dir / f"{code}{ext}"
        target_path.write_bytes(raw_bytes)

        actor = request.user if request.user.is_authenticated else None
        folder = MediaFolder.objects.filter(code="customer-uploads-private").first()
        asset = MediaAsset.objects.create(
            asset_code=code,
            name=Path(upload.name).name[:255],
            folder=folder,
            provider=MediaAsset.PROVIDER_LOCAL_PRIVATE,
            public_id=f"customer_uploads/{code}{ext}",
            resource_type=MediaAsset.RESOURCE_RAW,
            delivery_type=MediaAsset.DELIVERY_PRIVATE,
            format=ext.lstrip("."),
            file_size_bytes=len(raw_bytes),
            checksum=services.compute_sha256(raw_bytes),
            original_filename=Path(upload.name).name[:255],
            upload_status=MediaAsset.UPLOAD_UPLOADED,
            uploaded_by=actor,
        )
        MediaUploadHistory.objects.create(
            media_asset=asset,
            operation=MediaUploadHistory.OP_UPLOAD,
            new_public_id=asset.public_id,
            status=MediaUploadHistory.STATUS_SUCCESS,
            performed_by=actor,
        )
        return Response(MediaAssetSerializer(asset).data, status=status.HTTP_201_CREATED)


class AdminMediaFolderListCreateView(APIView):
    permission_classes = [RBACPermission]
    required_permission = "accounts.manage_product"

    def get(self, request: Request) -> Response:
        return Response(MediaFolderSerializer(MediaFolder.objects.all(), many=True).data)

    def post(self, request: Request) -> Response:
        ser = MediaFolderSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        obj = ser.save()
        return Response(MediaFolderSerializer(obj).data, status=status.HTTP_201_CREATED)


class AdminMediaAssetListView(APIView):
    permission_classes = [RBACPermission]
    required_permission = "accounts.manage_product"

    def get(self, request: Request) -> Response:
        qs = MediaAsset.objects.select_related("folder").filter(is_active=True)
        folder = request.query_params.get("folder")
        if folder:
            qs = qs.filter(folder__code=folder)
        q = request.query_params.get("q")
        if q:
            qs = qs.filter(name__icontains=q)
        return Response(MediaAssetSerializer(qs[:200], many=True).data)


class AdminSignedUploadView(APIView):
    permission_classes = [RBACPermission]
    required_permission = "accounts.manage_product"

    def post(self, request: Request) -> Response:
        folder_path = str(request.data.get("folder_path", "avn-nexora/products/"))
        resource_type = str(request.data.get("resource_type", "image"))
        public_id = request.data.get("public_id")
        try:
            payload = services.generate_signed_upload_params(
                folder_path=folder_path,
                resource_type=resource_type,
                public_id=str(public_id) if public_id else None,
            )
        except DjangoValidationError as exc:
            return Response({"detail": exc.messages[0]}, status=status.HTTP_400_BAD_REQUEST)
        return Response(payload)


class AdminRegisterAssetView(APIView):
    permission_classes = [RBACPermission]
    required_permission = "accounts.manage_product"

    def post(self, request: Request) -> Response:
        folder = None
        folder_code = request.data.get("folder_code")
        if folder_code:
            folder = MediaFolder.objects.filter(code=str(folder_code)).first()
        try:
            asset = services.register_existing_asset(
                asset_code=str(request.data["asset_code"]),
                name=str(request.data["name"]),
                public_id=str(request.data["public_id"]),
                secure_url=str(request.data["secure_url"]),
                cloudinary_asset_id=request.data.get("cloudinary_asset_id") or None,
                folder=folder,
                resource_type=str(request.data.get("resource_type", MediaAsset.RESOURCE_IMAGE)),
                checksum=str(request.data.get("checksum", "")),
                alt_text=str(request.data.get("alt_text", "")),
                actor=request.user,
            )
        except (KeyError, DjangoValidationError) as exc:
            msg = exc.messages[0] if isinstance(exc, DjangoValidationError) else f"Missing {exc}"
            return Response({"detail": msg}, status=status.HTTP_400_BAD_REQUEST)
        return Response(MediaAssetSerializer(asset).data, status=status.HTTP_201_CREATED)


class AdminSafeDeleteAssetView(APIView):
    permission_classes = [RBACPermission]
    required_permission = "accounts.manage_product"

    def post(self, request: Request, asset_id: int) -> Response:
        asset = get_object_or_404(MediaAsset, pk=asset_id)
        try:
            services.safe_delete_asset(asset, actor=request.user, destroy_remote=False)
        except DjangoValidationError as exc:
            return Response({"detail": exc.messages[0]}, status=status.HTTP_400_BAD_REQUEST)
        return Response({"status": "deleted", "asset_code": asset.asset_code})


class AdminProductMediaListCreateView(APIView):
    permission_classes = [RBACPermission]
    required_permission = "accounts.manage_product"

    def get(self, request: Request) -> Response:
        qs = ProductMedia.objects.select_related("media_asset").all()[:200]
        return Response(ProductMediaSerializer(qs, many=True).data)

    def post(self, request: Request) -> Response:
        ser = ProductMediaSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        obj = ser.save()
        return Response(ProductMediaSerializer(obj).data, status=status.HTTP_201_CREATED)


class AdminVariantMediaListCreateView(APIView):
    permission_classes = [RBACPermission]
    required_permission = "accounts.manage_product"

    def get(self, request: Request) -> Response:
        qs = VariantMedia.objects.select_related("media_asset").all()[:200]
        return Response(VariantMediaSerializer(qs, many=True).data)

    def post(self, request: Request) -> Response:
        ser = VariantMediaSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        obj = ser.save()
        return Response(VariantMediaSerializer(obj).data, status=status.HTTP_201_CREATED)


class AdminCategoryMediaListCreateView(APIView):
    permission_classes = [RBACPermission]
    required_permission = "accounts.manage_product"

    def get(self, request: Request) -> Response:
        qs = CategoryMedia.objects.select_related("media_asset").all()[:200]
        return Response(CategoryMediaSerializer(qs, many=True).data)

    def post(self, request: Request) -> Response:
        ser = CategoryMediaSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        obj = ser.save()
        return Response(CategoryMediaSerializer(obj).data, status=status.HTTP_201_CREATED)


class AdminBrandMediaListCreateView(APIView):
    permission_classes = [RBACPermission]
    required_permission = "accounts.manage_product"

    def get(self, request: Request) -> Response:
        qs = BrandMedia.objects.select_related("media_asset").all()[:200]
        return Response(BrandMediaSerializer(qs, many=True).data)

    def post(self, request: Request) -> Response:
        ser = BrandMediaSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        obj = ser.save()
        return Response(BrandMediaSerializer(obj).data, status=status.HTTP_201_CREATED)


class AdminMediaTransformationListCreateView(APIView):
    permission_classes = [RBACPermission]
    required_permission = "accounts.manage_product"

    def get(self, request: Request) -> Response:
        return Response(
            MediaTransformationSerializer(MediaTransformation.objects.all(), many=True).data
        )

    def post(self, request: Request) -> Response:
        ser = MediaTransformationSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        obj = ser.save()
        return Response(MediaTransformationSerializer(obj).data, status=status.HTTP_201_CREATED)


class AdminMediaTagListCreateView(APIView):
    permission_classes = [RBACPermission]
    required_permission = "accounts.manage_product"

    def get(self, request: Request) -> Response:
        return Response(MediaTagSerializer(MediaTag.objects.all(), many=True).data)

    def post(self, request: Request) -> Response:
        ser = MediaTagSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        obj = ser.save()
        return Response(MediaTagSerializer(obj).data, status=status.HTTP_201_CREATED)


class AdminMediaHistoryListView(APIView):
    permission_classes = [RBACPermission]
    required_permission = "accounts.manage_product"

    def get(self, request: Request) -> Response:
        return Response(
            MediaUploadHistorySerializer(MediaUploadHistory.objects.all()[:200], many=True).data
        )


class AdminMediaReportView(APIView):
    permission_classes = [RBACPermission]
    required_permission = "accounts.manage_product"

    def get(self, request: Request) -> Response:
        return Response(services.get_media_reports())
