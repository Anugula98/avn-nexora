from urllib.parse import urlparse

from django.core.exceptions import ValidationError

from common.cloudinary_storage import get_allowed_cloudinary_domains


def validate_menu_picture_url(value: str) -> None:
    """Accept only a picture on an allowed media host: the storefront loads no others."""
    parsed = urlparse(value)
    if parsed.scheme != "https" or parsed.netloc.lower() not in get_allowed_cloudinary_domains():
        raise ValidationError("Use an https:// link to a picture on Cloudinary.", code="host")


def validate_model_3d_url(value: str) -> None:
    """Accept only an https .glb file on an allowed media host (CLOUDINARY_ALLOWED_DOMAINS).

    The storefront downloads and parses this file in every visitor's browser.
    """
    parsed = urlparse(value)
    # Compare the whole netloc, so credentials or a port cannot disguise another host.
    if parsed.scheme != "https" or parsed.netloc.lower() not in get_allowed_cloudinary_domains():
        raise ValidationError("Use an https:// link to a file on Cloudinary.", code="host")
    if not parsed.path.lower().endswith(".glb"):
        raise ValidationError("The 3D model must be a .glb file.", code="extension")
