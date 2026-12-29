"""Social media pages are rows in Django admin: any number, in any order, on or off."""

from __future__ import annotations

from importlib import import_module

import pytest
from django.apps import apps
from django.contrib.auth.models import Group
from django.core.exceptions import ValidationError
from django.urls import reverse
from rest_framework.test import APIClient

from accounts.models import User
from accounts.rbac import ROLE_CONTENT_EDITOR, ROLE_FINANCE, ensure_rbac_groups
from audit.models import AuditLog
from editorial.models import SocialLink, SocialSettings
from editorial.social import social_links

pytestmark = pytest.mark.django_db


def _add(settings: SocialSettings, network: str, address: str, **values) -> SocialLink:
    link = SocialLink(settings=settings, network=network, address=address, **values)
    link.full_clean()
    link.save()
    return link


def _public() -> list[dict[str, str]]:
    return APIClient().get("/api/v1/cms/about/").json()["contact"]["social"]


def test_the_shop_gets_only_active_pages_in_their_order() -> None:
    settings = SocialSettings.objects.create()
    assert _public() == []
    youtube = _add(settings, "youtube", "avnnexora")
    _add(settings, "facebook", "avnnexora", is_active=False)
    _add(settings, "other", "https://example.com/us", name="Our forum")
    _add(settings, "instagram", "@avn.nexora", position=1)
    youtube.position = 5
    youtube.save()
    assert [(row["kind"], row["label"], row["follow"]) for row in _public()] == [
        ("instagram", "Instagram", "https://www.instagram.com/avn.nexora"),
        ("", "Our forum", "https://example.com/us"),
        ("youtube", "YouTube", "https://www.youtube.com/@avnnexora?sub_confirmation=1"),
    ]
    SocialLink.objects.update(is_active=False)
    assert _public() == []
    data = APIClient().get("/api/v1/cms/about/").json()
    assert "sameAs" not in data["structured_data"]["mainEntity"]


@pytest.mark.parametrize(
    ("network", "address", "name", "field"),
    [
        ("facebook", "javascript:alert(1)", "", "address"),
        ("facebook", "http://facebook.com/avn", "", "address"),
        ("instagram", "https://example.com/avn", "", "address"),
        ("instagram", "https://notinstagram.com/avn", "", "address"),
        ("x", "https://[bad", "", "address"),
        ("instagram", "example.com", "", "address"),
        ("other", "forum", "Forum", "address"),
        ("other", "https://example.com", "", "name"),
    ],
)
def test_a_wrong_link_is_refused(network, address, name, field) -> None:
    link = SocialLink(settings=SocialSettings(), network=network, address=address, name=name)
    with pytest.raises(ValidationError) as error:
        link.full_clean(exclude=["settings"])
    assert field in error.value.message_dict


def test_the_build_settings_no_longer_add_links(monkeypatch) -> None:
    monkeypatch.setenv("NEXT_PUBLIC_SOCIAL_LINKEDIN", "https://linkedin.com/company/x")
    assert _public() == []


def test_the_migration_copies_the_older_fields_once() -> None:
    row = SocialSettings.objects.create(
        x="https://x.com/avn", instagram="https://www.instagram.com/avn"
    )
    copy = import_module("editorial.migrations.0012_social_links").copy_links
    for _ in range(2):
        copy(apps, None)
    assert [(item["kind"], item["href"]) for item in social_links([])] == [
        ("instagram", "https://www.instagram.com/avn"),
        ("x", "https://x.com/avn"),
    ]
    row.refresh_from_db()
    assert row.x == "https://x.com/avn"  # kept for the version before


def _login(client, role: str) -> None:
    ensure_rbac_groups()
    user = User.objects.create_user(email="c@example.com", password="x-2026-Pass", is_staff=True)
    user.groups.add(Group.objects.get(name=role))
    client.force_login(user)


def _form(*rows: dict[str, object], initial: int = 0) -> dict[str, object]:
    data: dict[str, object] = {
        "whatsapp_visible": "on", "whatsapp_number": "", "whatsapp_message": "Hi",
        "links-TOTAL_FORMS": len(rows), "links-INITIAL_FORMS": initial,
    }
    for number, row in enumerate(rows):
        data |= {f"links-{number}-{key}": value for key, value in row.items()}
    return data


def test_content_staff_edit_everything_on_one_page(client) -> None:
    _login(client, ROLE_CONTENT_EDITOR)
    start = reverse("admin:editorial_socialsettings_changelist")
    assert client.get(start).url == reverse("admin:editorial_socialsettings_add")
    row = {"network": "instagram", "name": "", "address": "@avn", "is_active": "on", "position": 0}
    response = client.post(client.get(start).url, _form(row))
    assert response.status_code == 302, response.context["errors"]
    link = SocialLink.objects.get()
    assert (link.address, link.position) == ("https://www.instagram.com/avn", 1)
    url = client.get(start).url
    assert url == reverse("admin:editorial_socialsettings_change", args=[link.settings_id])
    assert "social media page" in client.get(url).content.decode().lower()

    saved = {**row, "id": link.pk, "settings": link.settings_id, "address": link.address}
    saved.pop("is_active")
    assert client.post(url, _form(saved, initial=1)).status_code == 302
    assert _public() == []
    entry = AuditLog.objects.filter(model_name="editorial.SocialSettings").latest("pk")
    assert entry.old_values["pages"][0][2] is True
    assert entry.new_values["pages"][0][2] is False
    # One record for the shop.
    assert client.get(reverse("admin:editorial_socialsettings_add")).status_code == 403


def test_other_staff_may_not_open_it(client) -> None:
    _login(client, ROLE_FINANCE)
    assert client.get(reverse("admin:editorial_socialsettings_changelist")).status_code == 403
