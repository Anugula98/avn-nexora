"""Django admin import, export and bulk actions must respect permissions (L-42, 2026-12-13).

The CSV/Excel pages only checked that the user was staff: an account with no permissions exported
the user list and imported `is_superuser=true` for itself. Several bulk actions needed only view
access.
"""

import pytest
from django.contrib import admin
from django.contrib.auth.models import Permission
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client
from django.urls import reverse

from accounts.models import User
from catalog.models import Brand
from common.admin_mixins import CSVAdminMixin

pytestmark = pytest.mark.django_db

CSV_ADMINS = [m for m, a in admin.site._registry.items() if isinstance(a, CSVAdminMixin)]
PAGES = [
    "import_csv_action",
    "download_template_action",
    "download_xlsx_template_action",
    "export_all_csv_action",
    "export_all_xlsx_action",
]
READ_ONLY_ACTIONS = {"export_selected_csv", "export_selected_xlsx"}
THIRD_PARTY_ACTIONS = {"render_tag_form"}  # django-taggit: merge product tags


def _client(*perms: str) -> tuple[Client, User]:
    """A staff account holding only the given Django permissions ("app.codename")."""
    user = User.objects.create_user(
        email="limited@avnnexora.in", password="x-Staff-Pass-1", is_staff=True
    )
    for perm in perms:
        app, codename = perm.split(".")
        user.user_permissions.add(
            Permission.objects.get(content_type__app_label=app, codename=codename)
        )
    client = Client()
    client.force_login(user)
    return client, user


def _upload(text: str) -> dict[str, SimpleUploadedFile]:
    return {"csv_file": SimpleUploadedFile("data.csv", text.encode())}


def test_every_import_and_export_page_refuses_staff_without_permission() -> None:
    client, _ = _client()
    assert len(CSV_ADMINS) > 50
    open_pages = []
    for model in CSV_ADMINS:
        for page in PAGES:
            url = reverse(f"admin:{model._meta.app_label}_{model._meta.model_name}_{page}")
            if client.get(url).status_code != 403:
                open_pages.append(url)
    assert open_pages == []


def test_staff_cannot_import_themselves_as_superuser() -> None:
    client, user = _client("accounts.add_user", "accounts.change_user", "accounts.view_user")
    res = client.post(
        reverse("admin:accounts_user_import_csv_action"),
        _upload(f"id,is_superuser\n{user.pk},true\n"),
    )
    assert res.status_code == 403
    user.refresh_from_db()
    assert user.is_superuser is False


def test_import_needs_add_and_change_but_export_needs_only_view() -> None:
    client, user = _client("catalog.view_brand", "catalog.change_brand")
    import_url = reverse("admin:catalog_brand_import_csv_action")
    data = "name,slug\nAcme,acme\n"
    assert client.get(reverse("admin:catalog_brand_export_all_csv_action")).status_code == 200
    page = client.get(reverse("admin:catalog_brand_changelist")).content.decode()
    assert "Export All CSV" in page
    assert "Import CSV" not in page
    assert client.post(import_url, _upload(data)).status_code == 403
    assert not Brand.objects.filter(slug="acme").exists()

    user.user_permissions.add(Permission.objects.get(codename="add_brand"))
    assert client.post(import_url, _upload(data)).status_code == 302
    assert Brand.objects.filter(slug="acme").exists()


def test_bulk_actions_that_change_data_declare_a_permission() -> None:
    unguarded = [
        f"{model._meta.label}.{name}"
        for model, model_admin in admin.site._registry.items()
        for func, name, _ in model_admin._get_base_actions()  # type: ignore[attr-defined]
        if name not in READ_ONLY_ACTIONS | THIRD_PARTY_ACTIONS
        and not getattr(func, "allowed_permissions", None)
    ]
    assert unguarded == []


def test_view_only_staff_cannot_run_a_bulk_change() -> None:
    brand = Brand.objects.create(name="Keep", slug="keep", is_active=True)
    client, _ = _client("catalog.view_brand")
    client.post(
        reverse("admin:catalog_brand_changelist"),
        {"action": "deactivate_selected", "_selected_action": [str(brand.pk)]},
    )
    brand.refresh_from_db()
    assert brand.is_active is True


def test_user_export_leaves_out_login_secrets() -> None:
    client, _ = _client("accounts.view_user")
    text = client.get(reverse("admin:accounts_user_export_all_csv_action")).content.decode()
    assert "limited@avnnexora.in" in text
    assert "mfa_secret" not in text
    assert "password" not in text


def test_duplicate_product_button_needs_add_permission() -> None:
    client, _ = _client("catalog.view_product")
    url = reverse("admin:catalog_product_duplicate_single_product_action", args=[1])
    assert client.get(url).status_code == 403


def test_only_superusers_grant_access_or_edit_superusers() -> None:
    boss = User.objects.create_superuser(email="boss@avnnexora.in", password="x-Boss-Pass-1")
    client, user = _client("accounts.view_user", "accounts.change_user", "accounts.delete_user")
    own = reverse("admin:accounts_user_change", args=[user.pk])
    form = client.get(own).context["adminform"].form
    for field in ("is_superuser", "is_staff", "groups", "user_permissions"):
        assert field not in form.fields
    assert "full_name" in form.fields  # ordinary details stay editable

    assert (
        client.post(
            reverse("admin:accounts_user_change", args=[boss.pk]), {"email": "taken@avnnexora.in"}
        ).status_code
        == 403
    )
    assert (
        client.post(
            reverse("admin:accounts_user_delete", args=[boss.pk]), {"post": "yes"}
        ).status_code
        == 403
    )
    boss.refresh_from_db()
    assert boss.email == "boss@avnnexora.in"

    chief = Client()
    chief.force_login(boss)
    assert "is_superuser" in chief.get(own).context["adminform"].form.fields
