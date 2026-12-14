from __future__ import annotations

from importlib import import_module
from typing import Any

import pytest
from django.apps import apps
from django.db import IntegrityError, connection, transaction
from rest_framework.test import APIClient

from accounts import services
from accounts.models import Address, User

pytestmark = pytest.mark.django_db
URL = "/api/v1/auth/addresses/"
HOME = {
    "label": "Home",
    "recipient_name": "DEMO Buyer",
    "phone": "9000000000",
    "line1": "10 DEMO Road",
    "city": "Bengaluru",
    "state": "Karnataka",
    "pin_code": "560001",
}


@pytest.fixture
def user() -> User:
    return User.objects.create_user(email="address@demo.invalid", password="StrongPassword!2026")


@pytest.fixture
def client(user: User) -> APIClient:
    api = APIClient()
    api.force_authenticate(user=user)
    return api


def test_first_address_is_default_and_the_default_can_only_move(client: APIClient) -> None:
    home = client.post(URL, HOME, format="json").json()
    office = client.post(URL, {**HOME, "label": "Office", "line1": "2"}, format="json").json()
    assert (home["is_default"], office["is_default"]) == (True, False)

    switched_off = client.patch(f"{URL}{home['id']}/", {"is_default": False}, format="json")
    assert switched_off.json()["is_default"] is True
    moved = client.patch(f"{URL}{office['id']}/", {"is_default": True}, format="json")
    assert moved.json()["is_default"] is True
    assert [row["id"] for row in client.get(URL).json()] == [office["id"], home["id"]]

    client.delete(f"{URL}{office['id']}/")
    assert client.get(URL).json()[0]["is_default"] is True


def test_an_exact_duplicate_returns_the_saved_address(client: APIClient) -> None:
    first = client.post(URL, HOME, format="json")
    again = client.post(URL, {**HOME, "label": "Other"}, format="json")
    assert (first.status_code, again.status_code) == (201, 200)
    assert first.json()["id"] == again.json()["id"]


def test_edit_checks_the_values_and_the_owner(client: APIClient) -> None:
    address = client.post(URL, HOME, format="json").json()
    detail = f"{URL}{address['id']}/"
    assert client.patch(detail, {"line2": "Flat 4"}, format="json").json()["line2"] == "Flat 4"
    assert client.patch(detail, {"pin_code": "060001"}, format="json").status_code == 400

    stranger = APIClient()
    stranger.force_authenticate(
        user=User.objects.create_user(email="other@demo.invalid", password="StrongPassword!2026")
    )
    assert stranger.patch(detail, {"city": "X"}, format="json").status_code == 404
    assert stranger.delete(detail).status_code == 404


@pytest.mark.parametrize(
    ("given", "saved"),
    [("karnataka", "Karnataka"), ("29", "Karnataka"), ("Jammu and Kashmir", "Jammu & Kashmir")],
)
def test_states_are_stored_by_their_official_name(
    client: APIClient, given: str, saved: str
) -> None:
    assert client.post(URL, {**HOME, "state": given}, format="json").json()["state"] == saved


def test_an_unknown_state_is_refused(client: APIClient) -> None:
    res = client.post(URL, {**HOME, "state": "Karnatka"}, format="json")
    assert res.status_code == 400
    assert "state" in res.json()


def test_a_failed_save_never_breaks_a_placed_order(
    user: User, monkeypatch: pytest.MonkeyPatch
) -> None:
    def fail(**kwargs: Any) -> None:
        raise IntegrityError("DEMO failure")

    monkeypatch.setattr(services, "save_address", fail)
    services.remember_delivery_address(user=user, address_data=HOME)
    assert not Address.objects.exists()


def test_database_allows_one_default(user: User) -> None:
    Address.objects.create(user=user, is_default=True, **HOME)
    with pytest.raises(IntegrityError), transaction.atomic():
        Address.objects.create(user=user, is_default=True, **HOME)


@pytest.mark.skipif(
    connection.vendor != "postgresql", reason="SQLite cannot drop a constraint in a transaction"
)
def test_migration_keeps_one_default_for_older_rows(user: User) -> None:
    older = Address.objects.create(user=user, is_default=True, **HOME)
    constraint = Address._meta.constraints[0]
    with connection.schema_editor() as editor:  # undone when the test rolls back
        editor.remove_constraint(Address, constraint)
    newest = Address.objects.create(user=user, is_default=True, **HOME)
    migration = import_module("accounts.migrations.0004_single_default_address")
    migration.keep_newest_default(apps, None)
    older.refresh_from_db()
    newest.refresh_from_db()
    assert (older.is_default, newest.is_default) == (False, True)
