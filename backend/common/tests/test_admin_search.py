"""Every link to another record in Django admin is a search box that each role can use."""

from __future__ import annotations

import pytest
from django.contrib import admin
from django.contrib.auth.models import Group
from django.test import RequestFactory

from accounts.models import User
from accounts.rbac import ALL_ROLES, ROLE_CUSTOMER, ensure_rbac_groups
from common.admin_search import _links, default_search_fields, may_edit_link

#: Pickers of Django and Wagtail themselves, and links to tables without an admin screen.
KEPT_AS_DROPDOWN = {
    "auth.Group.permissions",
    "accounts.User.user_permissions",
    "wagtaildocs.Document.collection",
    "wagtailimages.Image.collection",
    "taggit.TaggedItem.content_type",
    "inventory.GoodsReceiptItem.purchase_order_item",
    "labels.LabelJob.template_version",
    "support.HelpArticle.topic",  # five topics, edited in Wagtail
}


def _owners():
    for model, model_admin in admin.site._registry.items():
        yield model_admin, model, model_admin
        for inline in model_admin.inlines:
            yield inline, inline.model, model_admin


def test_every_link_is_a_search_box() -> None:
    left = [
        f"{model._meta.label}.{f.name}"
        for owner, model, _ in _owners()
        for f in _links(model)
        if f.name not in owner.autocomplete_fields and f.name not in owner.raw_id_fields
    ]
    assert sorted(set(left) - KEPT_AS_DROPDOWN) == []


def test_every_screen_can_be_searched() -> None:
    assert [m._meta.label for m, a in admin.site._registry.items() if not a.search_fields] == []


def test_default_search_prefers_code_and_name() -> None:
    from inventory.models import Warehouse

    assert default_search_fields(Warehouse)[:2] == ("code", "name")


@pytest.mark.django_db
@pytest.mark.parametrize("role", [r for r in ALL_ROLES if r != ROLE_CUSTOMER])
def test_each_role_can_search_the_links_it_may_edit(role) -> None:
    """A search box only shows records of screens the person may view."""
    ensure_rbac_groups()
    user = User.objects.create_user(email="search@avnnexora.in", password="x", is_staff=True)
    user.groups.add(Group.objects.get(name=role))
    request = RequestFactory().get("/admin/")
    request.user = user
    blind = []
    for owner, model, screen in _owners():
        if owner is not screen:  # an inline table: check it as the parent screen builds it
            owner = owner(screen.model, admin.site)
            can_add = owner.has_add_permission(request, None)
            can_edit = can_add or owner.has_change_permission(request)
        else:
            can_edit = owner.has_add_permission(request) or owner.has_change_permission(request)
        if not can_edit:
            continue
        read_only = set(owner.get_readonly_fields(request))
        for name in owner.autocomplete_fields:
            if name in read_only:
                continue
            target = model._meta.get_field(name).related_model
            linked = admin.site._registry[target]
            may_search = linked.has_view_permission(request) or may_edit_link(
                admin.site, request, model
            )
            if not may_search:
                blind.append(f"{model._meta.label}.{name} -> {target._meta.label}")
    assert blind == []


@pytest.mark.django_db
def test_the_search_answers_whoever_may_edit_the_link(client) -> None:
    """A support agent can find a colleague to assign; a content editor cannot search users."""
    from accounts.rbac import ROLE_CONTENT_EDITOR, ROLE_SUPPORT_AGENT

    ensure_rbac_groups()
    User.objects.create_user(email="colleague@avnnexora.in", password="x", is_staff=True)
    url = (
        "/admin/autocomplete/?app_label=support&model_name=supportticket"
        "&field_name=assigned_to&term=colleague"
    )
    for role, expected in ((ROLE_SUPPORT_AGENT, 200), (ROLE_CONTENT_EDITOR, 403)):
        email = f"{role[:4].lower()}@avnnexora.in"
        user = User.objects.create_user(email=email, password="x", is_staff=True)
        user.groups.add(Group.objects.get(name=role))
        client.force_login(user)
        session = client.session
        session["two_step"] = "done"
        session.save()
        response = client.get(url)
        assert response.status_code == expected, role
        if expected == 200:
            assert "colleague@avnnexora.in" in response.content.decode()
