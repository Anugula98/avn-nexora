"""drf_spectacular post-processing hooks."""

from __future__ import annotations

from typing import Any


def mark_response_fields_required(result: dict[str, Any], **kwargs: Any) -> dict[str, Any]:
    """Mark every readable property of a *response* component as required.

    DRF's ``to_representation`` always emits every non-write-only field, but drf_spectacular
    copies the input optionality (``required=False`` from model defaults) into response
    components too. With ``COMPONENT_SPLIT_REQUEST`` the request side lives in separate
    ``*Request`` components, so marking response properties required makes the generated
    frontend types match what the API actually sends. Request components are untouched.
    """
    schemas = result.get("components", {}).get("schemas", {})
    for name, schema in schemas.items():
        if name.endswith("Request") or name.startswith("Patched"):
            continue
        props = schema.get("properties")
        if schema.get("type") != "object" or not props:
            continue
        readable = [key for key, prop in props.items() if not prop.get("writeOnly")]
        if readable:
            schema["required"] = readable
    return result
