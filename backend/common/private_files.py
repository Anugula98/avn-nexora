"""Expiring download links for private files.

A link is not enough on its own: the view also checks that the signed-in person may see the file.
"""

from __future__ import annotations

import io
from typing import Any

from django.core import signing
from django.http import FileResponse
from django.urls import reverse
from rest_framework import serializers
from rest_framework.exceptions import PermissionDenied

LINK_MAX_AGE_SECONDS = 300
_SALT = "avn_nexora.private_file"


class PrivateFileLinkSerializer(serializers.Serializer):
    download_url = serializers.CharField()
    expires_in = serializers.IntegerField()


def private_file_link(url_name: str, pk: Any) -> dict[str, Any]:
    token = signing.dumps([url_name, str(pk)], salt=_SALT)
    return {
        "download_url": f"{reverse(url_name, args=[pk])}?token={token}",
        "expires_in": LINK_MAX_AGE_SECONDS,
    }


def check_private_file_token(token: str, url_name: str, pk: Any) -> None:
    try:
        target = signing.loads(token, salt=_SALT, max_age=LINK_MAX_AGE_SECONDS)
    except signing.SignatureExpired as exc:
        raise PermissionDenied("This download link has expired. Open it again.") from exc
    except signing.BadSignature as exc:
        raise PermissionDenied("This download link is not valid.") from exc
    if target != [url_name, str(pk)]:
        raise PermissionDenied("This download link is not valid.")


def private_file_response(content: bytes, *, name: str, content_type: str) -> FileResponse:
    return FileResponse(
        io.BytesIO(content), as_attachment=True, filename=name, content_type=content_type,
        headers={"Cache-Control": "private, no-store", "X-Content-Type-Options": "nosniff"},
    )
