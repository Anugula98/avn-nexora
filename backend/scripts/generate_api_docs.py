"""Generate the API reference from the URL resolver, the views and the OpenAPI schema.

    python scripts/generate_api_docs.py          # write the files
    python scripts/generate_api_docs.py --check  # exit 1 if a file is out of date

Writes docs/07-api/API_CATALOG.md (every operation with its ID and access) and one file per
area in docs/07-api/api-modules/. Access comes from the permission classes, shapes from
frontend/openapi/schema.yml, and status codes, body fields, services and tables from the code of
the view method. The purpose of each operation is written by hand in
docs/_source/api_purposes.txt; an operation without one stops the script.
"""

# ruff: noqa: E501  (long lines are Markdown text)
from __future__ import annotations

import ast
import inspect
import json
import re
import sys
import textwrap
from collections import defaultdict
from functools import cache
from pathlib import Path
from typing import Any

from docs_common import DOCS, REPO, Ids, cell, read_notes, setup_django, write_or_check

setup_django()

import yaml  # noqa: E402
from django.db import models  # noqa: E402
from django.urls import URLResolver, get_resolver  # noqa: E402
from rest_framework import serializers  # noqa: E402

CATALOG = DOCS / "07-api" / "API_CATALOG.md"
MODULES = DOCS / "07-api" / "api-modules"
METHOD_ORDER = {"GET": 0, "POST": 1, "PUT": 2, "PATCH": 3, "DELETE": 4}
MAX_FIELDS = 14

STATUS_TEXT = {
    "200": "Success",
    "201": "Created",
    "202": "Accepted",
    "204": "Success, no body",
    "302": "Redirect",
    "400": "The input is invalid, or a business rule refuses the request",
    "403": "Not signed in, not allowed, or the CSRF token is missing",
    "404": "Not found, not visible to this caller, or hidden by a feature flag",
    "409": "The price or stock changed; the client must confirm the new values",
    "413": "The upload is too large",
    "429": "Too many requests",
    "502": "An outside provider gave an unusable answer",
    "503": "An outside provider, storage, email or the database is unavailable",
}


def walk(patterns: Any, prefix: str = "") -> Any:
    for p in patterns:
        if isinstance(p, URLResolver):
            yield from walk(p.url_patterns, prefix + str(p.pattern))
        else:
            yield (prefix + str(p.pattern)).replace("^", "").replace("$", ""), p.callback


def methods(callback: Any) -> list[str]:
    actions = getattr(callback, "actions", None)
    if actions:
        return sorted(m.upper() for m in actions)
    cls = getattr(callback, "cls", None) or getattr(callback, "view_class", None)
    if cls is None:
        return ["GET"]
    return sorted(
        m.upper() for m in cls.http_method_names if m not in ("options", "head") and hasattr(cls, m)
    )


def access(callback: Any) -> str:
    cls = getattr(callback, "cls", None)
    if cls is None:
        return "Public (published content)"
    names = [p.__name__ for p in cls.permission_classes]
    flags = [n.removeprefix("FlagRequired_") for n in names if n.startswith("FlagRequired_")]
    if "RBACPermission" in names:
        text = f"Staff: `{getattr(cls, 'required_permission', None) or 'none declared (denied)'}`"
    elif "AllowAny" in names:
        text = "Public"
    elif "IsAuthenticated" in names:
        text = "Signed in"
    else:
        text = ", ".join(names) or "Public"
    if flags:
        text += f" · behind flag `{', '.join(flags)}`"
    return text


def area_of(route: str) -> str:
    parts = route.split("/")
    if parts[1] == "v1":
        key = parts[3] if parts[2] == "admin" and len(parts) > 3 else parts[2]
    else:
        key = parts[1] if parts[1] != "v2" else "cms-v2"
    return key


# --- The OpenAPI schema ------------------------------------------------------------------------

SCHEMA = yaml.safe_load((REPO / "frontend/openapi/schema.yml").read_text(encoding="utf-8"))
COMPONENTS = SCHEMA["components"]["schemas"]


def resolve(schema: dict[str, Any]) -> tuple[str, dict[str, Any]]:
    """The component name ("" for an inline one) and the schema it points to."""
    for key in ("allOf", "oneOf", "anyOf"):
        if key in schema and schema[key]:
            return resolve(schema[key][0])
    if "$ref" in schema:
        name = schema["$ref"].split("/")[-1]
        return name, resolve(COMPONENTS[name])[1]
    return "", schema


SAMPLES = {
    "date-time": "2026-12-17T10:30:00+05:30",
    "date": "2026-12-17",
    "uuid": "00000000-0000-4000-8000-000000000001",
    "email": "customer@example.com",
    "uri": "https://shop.example.com/path",
    "decimal": "499.00",
    "binary": "(file)",
}


def sample(schema: dict[str, Any], depth: int = 0) -> Any:
    name, body = resolve(schema)
    if "enum" in body:
        return body["enum"][0]
    kind = body.get("type")
    if isinstance(kind, list):
        kind = next((k for k in kind if k != "null"), "string")
    if kind == "array":
        return [sample(body.get("items", {}), depth + 1)] if depth < 3 else []
    if kind == "object" or "properties" in body:
        if depth >= 3:
            return {}
        return {
            key: sample(value, depth + 1)
            for key, value in list(body.get("properties", {}).items())[:MAX_FIELDS]
        }
    if kind == "integer":
        return 1
    if kind == "number":
        return 1.0
    if kind == "boolean":
        return True
    return SAMPLES.get(body.get("format", ""), "text")


def field_rows(schema: dict[str, Any]) -> list[str]:
    _, body = resolve(schema)
    required = set(body.get("required", []))
    rows = []
    for name, value in body.get("properties", {}).items():
        _, f = resolve(value)
        if value.get("readOnly") or f.get("readOnly"):
            continue
        rules = [
            text
            for key, text in (
                ("maxLength", "at most {} characters"),
                ("minLength", "at least {} characters"),
                ("minimum", "at least {}"),
                ("maximum", "at most {}"),
                ("pattern", "pattern `{}`"),
            )
            if key in f
            for text in [text.format(f[key])]
        ]
        if "enum" in f:
            rules.append("one of " + ", ".join(f"`{v}`" for v in f["enum"] if v != ""))
        kind = f.get("type", "any")
        kind = "/".join(kind) if isinstance(kind, list) else kind
        shown = f.get("format") or kind
        rows.append(
            f"| `{name}` | {cell(shown)} | {'Yes' if name in required else 'No'} "
            f"| {cell('; '.join(rules)) or '—'} |"
        )
    return rows


# --- The view code -----------------------------------------------------------------------------


@cache
def source_of(obj: Any) -> str:
    try:
        return textwrap.dedent(inspect.getsource(obj))
    except (OSError, TypeError):
        return ""


def names_in(obj: Any) -> set[str]:
    """Every plain name and "module.attribute" used in the code of a function."""
    text = source_of(obj)
    if not text:
        return set()
    found: set[str] = set()
    for node in ast.walk(ast.parse(text)):
        if isinstance(node, ast.Name):
            found.add(node.id)
        elif isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name):
            found.add(f"{node.value.id}.{node.attr}")
        elif isinstance(node, ast.ImportFrom | ast.Import):
            continue
    return found


def look_up(name: str, scope: dict[str, Any]) -> Any:
    first, _, rest = name.partition(".")
    value = scope.get(first)
    return getattr(value, rest, None) if rest and inspect.ismodule(value) else value


def is_local(obj: Any) -> bool:
    try:
        path = Path(inspect.getfile(inspect.unwrap(obj))).resolve()
    except (TypeError, OSError):
        return False
    return REPO / "backend" in path.parents and ".venv" not in path.parts


@cache
def uses(func: Any, depth: int = 3) -> tuple[frozenset[str], frozenset[str]]:
    """(service functions, tables) that a function uses, following our own functions."""
    services: set[str] = set()
    tables: set[str] = set()
    scope = getattr(inspect.unwrap(func), "__globals__", {})
    for name in names_in(func):
        value = look_up(name, scope)
        if inspect.isclass(value) and issubclass(value, models.Model) and is_local(value):
            if not value._meta.abstract:
                tables.add(value._meta.label)
        elif inspect.isfunction(value) and is_local(value) and depth:
            inner = uses(value, depth - 1)
            module = value.__module__
            if not module.endswith((".views", "permissions")) and not module.startswith("common."):
                services.add(f"{module}.{value.__name__}")
            tables |= inner[1]
    return frozenset(services), frozenset(tables)


def own_serializer(func: Any) -> type[serializers.Serializer] | None:
    """The serializer a view method checks request.data with, if any."""
    match = re.search(r"(\w+)\(\s*(?:\w+,\s*)?data=request\.data", source_of(func))
    value = look_up(match[1], inspect.unwrap(func).__globals__) if match else None
    is_serializer = inspect.isclass(value) and issubclass(value, serializers.Serializer)
    return value if is_serializer else None


def body_fields(func: Any) -> list[str]:
    """Names the code reads from request.data when the schema does not describe the body."""
    text = source_of(func)
    prefix = r"(?:request\.data|data|payload|body)"
    found = re.findall(prefix + r"""(?:\.get\(|\[)\s*["'](\w+)["']""", text)
    return list(dict.fromkeys(found))


def query_fields(func: Any) -> list[str]:
    found = re.findall(
        r"""query_params(?:\.get|\.getlist)?[\(\[]\s*["'](\w+)["']""", source_of(func)
    )
    return list(dict.fromkeys(found))


def status_codes(func: Any, cls: Any, route: str, declared: list[str], verb: str) -> list[str]:
    text = source_of(func)
    if cls is not None:
        for name, member in vars(cls).items():  # helpers of the same view
            if inspect.isfunction(member) and f"self.{name}(" in text:
                text += source_of(member)
    codes = set(declared) | set(re.findall(r"HTTP_(\d{3})_", text))
    if re.search(r"raise_exception=True|ValidationError|ValueError", text):
        codes.add("400")
    if "get_object_or_404" in text or "Http404" in text or "NotFound" in text:
        codes.add("404")
    if "PermissionDenied" in text:
        codes.add("403")
    if "payment_unavailable" in text:
        codes.add("503")
    names = [p.__name__ for p in getattr(cls, "permission_classes", [])]
    if "AllowAny" not in names and cls is not None and "v2" not in route:
        codes.add("403")
    if any(n.startswith("FlagRequired_") for n in names):
        codes.add("404")
    return sorted(codes)


@cache
def shop_files() -> dict[str, str]:
    root = REPO / "frontend" / "src"
    return {
        path.relative_to(REPO).as_posix(): path.read_text(encoding="utf-8")
        for path in sorted(root.rglob("*.ts*"), key=Path.as_posix)  # same order on Windows
        if "__tests__" not in path.parts
        and path.name != "schema.d.ts"
        and "contract" not in path.parts
    }


def callers(route: str) -> list[str]:
    """Shop source files with a string that matches the route."""
    path = route.removeprefix("api/v1").rstrip("/") if route.startswith("api/v1/") else "/" + route
    pattern = re.compile(
        r"""["'`](?:\$\{[A-Z_]+\})?"""
        + re.sub(
            r"<[^>]+>",
            r"(?:\\$\\{(?:[^{}]|\\{[^{}]*\\})*\\}|[\\w-]+)",
            re.escape(path).replace(r"\<", "<").replace(r"\>", ">").replace(r"\:", ":"),
        )
        + r"""/?(?:["'`?]|\$\{)"""
    )
    return [name for name, text in shop_files().items() if pattern.search(text)]


# --- Writing -----------------------------------------------------------------------------------


def purpose(notes: dict[str, list[str]], callback: Any, verb: str) -> str:
    cls = getattr(callback, "cls", None)
    name = cls.__name__ if cls else callback.__name__
    text = notes.get(name, [""])[0]
    if "=" in text:
        parts = dict(part.strip().split("=", 1) for part in text.split(" ; "))
        text = parts.get(verb, "")
    if not text:
        print(f"docs/_source/api_purposes.txt has no purpose for {name} {verb}")
        sys.exit(1)
    return text.rstrip(".")


def json_block(value: Any) -> list[str]:
    return ["```json", json.dumps(value, indent=2, ensure_ascii=False), "```", ""]


def operation(api_id: str, route: str, verb: str, callback: Any, text: str) -> list[str]:
    cls = getattr(callback, "cls", None)
    action = getattr(callback, "actions", {}) or {}
    func = getattr(cls, action.get(verb.lower(), verb.lower()), None) if cls else callback
    spec = SCHEMA["paths"].get("/" + re.sub(r"<(?:\w+:)?(\w+)>", r"{\1}", route), {})
    op = spec.get(verb.lower(), {})
    who = access(callback)
    lines = [f"## {api_id} · {verb} `/{route}`", "", f"{text}.", ""]
    login = "Signed session cookie" if who.startswith(("Staff", "Signed")) else "None needed"
    if cls is not None and verb != "GET" and "csrf_exempt" not in source_of(cls):
        login += "; with a session, also the `X-CSRFToken` header"
    lines += ["| | |", "| --- | --- |", f"| Access | {who} |", f"| Authentication | {login} |"]
    view = f"{callback.__module__}.{cls.__name__ if cls else callback.__name__}"
    lines.append(f"| View | `{view}` |")
    services, tables = uses(func) if func is not None else (frozenset(), frozenset())
    if services:
        lines.append("| Services | " + ", ".join(f"`{s}`" for s in sorted(services)) + " |")
    if tables:
        lines.append("| Related tables | " + ", ".join(f"`{t}`" for t in sorted(tables)) + " |")
    used_by = callers(route)
    lines.append(
        "| Called by | "
        + (
            ", ".join(f"`{f}`" for f in used_by)
            or "No shop page found; staff tool, provider or API only"
        )
        + " |"
    )
    lines.append("")

    params = [p for p in op.get("parameters", []) if p["in"] in ("path", "query")]
    known = {p["name"] for p in params}
    rows = [
        f"| `{p['name']}` | {p['in']} | {p['schema'].get('format') or p['schema'].get('type', 'any')} "
        f"| {'Yes' if p.get('required') else 'No'} | {cell(p.get('description', '')) or '—'} |"
        for p in params
    ]
    for match in re.finditer(r"<(?:(\w+):)?(\w+)>", route):
        if match[2] not in known:
            rows.append(f"| `{match[2]}` | path | {match[1] or 'string'} | Yes | — |")
    if func is not None:
        rows += [
            f"| `{name}` | query | string | No | Read by the code |"
            for name in query_fields(func)
            if name not in known
        ]
    if rows:
        lines += ["**Parameters**", "", "| Name | In | Type | Required | Notes |"]
        lines += ["| --- | --- | --- | --- | --- |", *rows, ""]

    if verb in ("POST", "PUT", "PATCH"):
        content = op.get("requestBody", {}).get("content", {})
        kind = next(iter(content), "application/json")
        schema = content.get(kind, {}).get("schema", {})
        fields = field_rows(schema)
        example = sample(schema) if fields else None
        serializer = own_serializer(func)
        if fields:
            table = ["| Field | Type | Required | Rules |", "| --- | --- | --- | --- |", *fields]
            lines += [f"**Request body** (`{kind}`)", "", *table, ""]
        elif serializer is not None:
            shown = serializer().fields.items()
            table = ["| Field | Type | Required |", "| --- | --- | --- |"]
            table += [
                f"| `{name}` | {type(f).__name__.removesuffix('Field').lower()} "
                f"| {'Yes' if f.required else 'No'} |"
                for name, f in shown
                if not f.read_only
            ]
            lines += [f"**Request body** (`{kind}`, checked by `{serializer.__name__}`)", ""]
            lines += [*table, ""]
        elif names := body_fields(func):
            lines += ["**Request body**: the schema does not describe it. The code reads "]
            lines[-1] += ", ".join(f"`{n}`" for n in names) + "."
            lines.append("")
            example = dict.fromkeys(names, "…")
        else:
            lines += ["**Request body**: none described by the schema or read by name.", ""]
        if example:
            lines += ["Example request:", "", *json_block(example)]

    responses = op.get("responses", {})
    codes = status_codes(func, cls, route, list(responses), verb) if func is not None else []
    if not responses and not any(c.startswith("2") for c in codes):
        codes = ["200", *codes]
    lines += ["**Responses**", "", "| Status | Meaning |", "| --- | --- |"]
    lines += [f"| {c} | {STATUS_TEXT.get(c, 'See the code')} |" for c in codes]
    lines.append("")
    for code, response in responses.items():
        content = response.get("content", {})
        if not content:
            continue
        schema = next(iter(content.values())).get("schema", {})
        name, body = resolve(schema)
        if body.get("type") == "array":
            name = resolve(body.get("items", {}))[0]
            name = f"list of {name}" if name else "list"
        example = sample(schema)
        if example in ({}, [{}], "text"):
            lines += [f"The schema does not describe the {code} body; see the view.", ""]
            continue
        title = f"Example {code} response" + (f" (`{name}`)" if name else "")
        lines += [f"{title}:", "", *json_block(example)]
    return lines


def render() -> dict[Path, str]:
    notes = read_notes("api_purposes.txt")
    ids = Ids()
    groups: dict[str, list[tuple[str, str, Any]]] = defaultdict(list)
    routes = 0
    for route, callback in walk(get_resolver().url_patterns):
        if route.startswith("api/"):
            routes += 1
            for verb in methods(callback):
                groups[area_of(route)].append((route, verb, callback))
    for area in groups:
        groups[area].sort(key=lambda op: (op[0], METHOD_ORDER[op[1]]))

    operations = sum(len(v) for v in groups.values())
    generated = (
        "> Generated by `backend/scripts/generate_api_docs.py`. Do not edit by hand: run the script "
        "after\n> changing routes, views, serializers or permissions. CI runs it with `--check`."
    )
    catalog = [
        "# API catalogue",
        "",
        generated,
        "",
        f"**{routes} routes** with **{operations} operations** in {len(groups)} areas. Conventions: "
        "[API standards](API_STANDARDS.md).",
        "Signing in: [authentication](AUTHENTICATION.md). Who may call what: "
        "[authorization](AUTHORIZATION.md).",
        "",
        "**Public** needs no sign-in, but a guest must send an order's email or lookup token to see "
        "that order.",
        "**Signed in** needs a session. **Staff** needs the named permission. A route behind a flag "
        "answers 404 while",
        "the flag is off. `backend/common/tests/test_permission_matrix.py` tests the access of every "
        "route.",
        "",
        "Outside `/api/`: `GET /healthz` (process is up), `GET /readyz` (database and cache answer) "
        "and `GET /metrics`",
        "(Prometheus, bearer token `METRICS_TOKEN`).",
        "",
        "| Area | Operations |",
        "| --- | ---: |",
        *[f"| [{a}](api-modules/{a}.md) | {len(groups[a])} |" for a in sorted(groups)],
        "",
    ]
    files: dict[Path, str] = {}
    for area in sorted(groups):
        catalog += [f"## {area}", "", "| ID | Method | Route | Purpose | Access |"]
        catalog.append("| --- | --- | --- | --- | --- |")
        page = [
            f"# API: {area}",
            "",
            generated,
            "",
            "Field tables and examples come from the OpenAPI schema. Example values are made up, and "
            "an example shows at",
            f"most {MAX_FIELDS} fields per object. Every operation can also answer 503 when the "
            "database cannot be reached.",
            "Error bodies: [error codes](../ERROR_CODES.md).",
            "",
        ]
        for route, verb, callback in groups[area]:
            api_id = ids.get("API", f"{verb} /{route}")
            text = purpose(notes, callback, verb)
            anchor = re.sub(r"[^\w\- ]", "", f"{api_id} · {verb} /{route}".lower()).replace(
                " ", "-"
            )
            catalog.append(
                f"| [{api_id}](api-modules/{area}.md#{anchor}) | {verb} | `/{route}` | {text} "
                f"| {access(callback)} |"
            )
            page += operation(api_id, route, verb, callback, text)
        catalog.append("")
        files[MODULES / f"{area}.md"] = "\n".join(page).rstrip() + "\n"
    files[CATALOG] = "\n".join(catalog).rstrip() + "\n"
    files[DOCS / "_source" / "ids.json"] = ids.text()
    return files


if __name__ == "__main__":
    write_or_check(render(), "generate_api_docs.py")
