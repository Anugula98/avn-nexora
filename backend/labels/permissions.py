"""Per-method permission for label views, readable by the API docs generator.

``RBACPermission`` reads ``view.required_permission`` on the view instance. A view that lets
printing staff read but only designers change sets ``read_permission`` and
``write_permission`` and uses ``required_permission = MethodPermission()``. On a view instance it
gives the permission for the request's method; read from the class (as
``scripts/generate_api_docs.py`` does) it gives both, as text for the documentation.
"""

from __future__ import annotations

from typing import Any


class MethodPermission:
    def __get__(self, view: Any, owner: type) -> str:
        read: str = getattr(owner, "read_permission")  # noqa: B009 (set on every view using this)
        write: str = getattr(owner, "write_permission")  # noqa: B009
        if view is None:
            return read if read == write else f"{read} to read, {write} to change"
        return read if view.request.method in ("GET", "HEAD", "OPTIONS") else write
