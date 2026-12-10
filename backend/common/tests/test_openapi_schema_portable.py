"""The committed OpenAPI schema must not depend on the OS that generated it.

drf-spectacular guesses the common path prefix with os.path.commonpath, which returns
'\\api\\v1' on Windows and '/api/v1' on Linux, so operation ids and tags differed between a
developer's machine and CI. Generate under both path flavours and require identical output.
"""

import ntpath
import os
import posixpath
import types

import pytest
from drf_spectacular.generators import SchemaGenerator


def _schema_with(monkeypatch: pytest.MonkeyPatch, commonpath) -> dict:
    # Replace only the generator module's view of os.path, never the real module.
    fake_path = types.SimpleNamespace(**{**vars(os.path), "commonpath": commonpath})
    monkeypatch.setattr("drf_spectacular.generators.os", types.SimpleNamespace(path=fake_path))
    return SchemaGenerator().get_schema(request=None, public=True)


def _operations(schema: dict) -> dict[tuple[str, str], tuple[str, tuple[str, ...]]]:
    return {
        (path, method): (op["operationId"], tuple(op.get("tags", ())))
        for path, item in schema["paths"].items()
        for method, op in item.items()
    }


def test_schema_is_identical_on_windows_and_linux(monkeypatch: pytest.MonkeyPatch) -> None:
    windows = _operations(_schema_with(monkeypatch, ntpath.commonpath))
    linux = _operations(_schema_with(monkeypatch, posixpath.commonpath))
    differing = [key for key in windows if windows[key] != linux.get(key)]
    assert not differing, f"{len(differing)} operations differ, e.g. {differing[:3]}"


def test_operation_ids_do_not_carry_the_version_prefix(monkeypatch: pytest.MonkeyPatch) -> None:
    ops = _operations(_schema_with(monkeypatch, posixpath.commonpath))
    assert ops[("/api/v1/wishlist/", "get")] == ("wishlist_retrieve", ("wishlist",))
