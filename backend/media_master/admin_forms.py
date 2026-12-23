from __future__ import annotations

from typing import Any

from django import forms
from django.utils.crypto import get_random_string
from django.utils.html import format_html
from unfold.admin import TabularInline
from unfold.widgets import UnfoldAdminFileFieldWidget

from media_master.library import upload_picture
from media_master.models import MediaAsset, MediaLink

_FOLDERS = {"variant": "products", "product": "products", "category": "categories"}


def picture_preview(url: str, size: int = 56) -> str:
    if not url:
        return "—"
    return format_html(
        '<img src="{}" alt="" style="height:{}px;width:{}px;object-fit:cover;border-radius:6px" />',
        url,
        size,
        size,
    )


class PictureUploadForm(forms.ModelForm):
    upload_image = forms.ImageField(
        required=False, label="Upload a picture", widget=UnfoldAdminFileFieldWidget
    )


class MediaAssetForm(PictureUploadForm):
    class Meta:
        model = MediaAsset
        fields = ("name", "asset_code", "secure_url", "alt_text", "is_illustration")

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self.fields["upload_image"].help_text = (
            "On an existing picture, this replaces it everywhere it is used."
        )
        if "asset_code" in self.fields:
            self.fields["asset_code"].required = False
            self.fields["asset_code"].help_text = "Leave empty to create one."

    def clean_asset_code(self) -> str:
        return self.cleaned_data.get("asset_code") or f"img-{get_random_string(16).lower()}"

    def clean(self) -> dict[str, Any]:
        cleaned = super().clean() or {}
        upload = cleaned.get("upload_image")
        if upload and not self.errors:
            values = upload_picture(upload, folder="library")
            cleaned["secure_url"] = values.pop("secure_url")
            for name, value in values.items():
                setattr(self.instance, name, value)
        elif not upload and not cleaned.get("secure_url") and "secure_url" not in self.errors:
            self.add_error("upload_image", "Upload a picture or enter its address.")
        elif "secure_url" in self.changed_data:
            self.instance.thumb_url = self.instance.medium_url = ""
            self.instance.upload_status = MediaAsset.UPLOAD_UPLOADED
        return cleaned


class MediaLinkForm(PictureUploadForm):
    """Use a picture from the library, or upload a new one into it."""

    class Meta:
        model = MediaLink
        fields = "__all__"

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self.fields["media_asset"].required = False
        self.fields["media_asset"].label = "Or choose from the library"

    def clean(self) -> dict[str, Any]:
        cleaned = super().clean() or {}
        upload = cleaned.get("upload_image")
        if not upload and not cleaned.get("media_asset"):
            self.add_error("upload_image", "Upload a picture or choose one from the library.")
        if upload and not self.errors:
            target = next((name for name in _FOLDERS if cleaned.get(name)), None)
            values = upload_picture(upload, folder=_FOLDERS.get(target or "", "library"))
            alt_text = cleaned.get("alt_text") or ""
            cleaned["media_asset"] = MediaAsset.objects.create(
                asset_code=f"img-{get_random_string(16).lower()}",
                name=(alt_text or values["original_filename"] or "Picture")[:255],
                alt_text=alt_text,
                **values,
            )
        return cleaned


class StandaloneMediaLinkForm(MediaLinkForm):
    """The picture's own page, where the place it is used must be chosen too."""

    def clean(self) -> dict[str, Any]:
        targets = [
            name
            for name in ("product", "category", "brand", "site_slot")
            if self.cleaned_data.get(name)
        ]
        variant = self.cleaned_data.get("variant")
        if variant and not targets:
            targets = ["product"]
        if len(targets) != 1:
            self.add_error(
                None, "Choose one place: a product, category, brand or website picture."
            )
        elif variant and (
            targets != ["product"]
            or self.cleaned_data.get("product") not in (None, variant.product)
        ):
            self.add_error("variant", "This variant belongs to another product.")
        return super().clean()


class MediaLinkInline(TabularInline):
    model = MediaLink
    form = MediaLinkForm
    extra = 0
    tab = True
    verbose_name = "picture"
    verbose_name_plural = "pictures"
    autocomplete_fields = ("media_asset",)
    readonly_fields = ("preview",)
    fields: tuple[str, ...] = (
        "preview", "upload_image", "media_asset", "alt_text", "position", "is_primary", "is_active",
    )

    def get_queryset(self, request: Any) -> Any:
        return super().get_queryset(request).select_related("media_asset")

    def preview(self, obj: MediaLink) -> str:
        return picture_preview(obj.thumb_url or obj.image_url) if obj.media_asset_id else "—"


class ProductMediaLinkInline(MediaLinkInline):
    fields = (
        "preview", "upload_image", "media_asset", "variant", "media_role",
        *MediaLinkInline.fields[3:],
    )

    def get_formset(self, request: Any, obj: Any = None, **kwargs: Any) -> Any:
        formset = super().get_formset(request, obj, **kwargs)
        variants = formset.form.base_fields["variant"]
        variants.queryset = (
            variants.queryset.filter(product=obj) if obj else variants.queryset.none()
        )
        return formset
