"""The Services page names only the materials that the custom print form offers."""

import json
from importlib import import_module

import pytest
from django.apps import apps

from editorial.content_pages import services_values
from editorial.models import ServicesPage

pytestmark = pytest.mark.django_db


def test_the_old_list_is_corrected_and_another_list_is_kept() -> None:
    page = ServicesPage.objects.first()
    if page is None:
        pytest.skip("this database has no Services page")
    old = services_values()["services"].replace('["PLA+", "PETG"]', '["PLA", "PETG", "ABS", "TPU"]')
    ServicesPage.objects.filter(pk=page.pk).update(services=old, latest_revision=None)
    import_module("editorial.migrations.0012_materials_we_print").correct(apps, None)
    page = ServicesPage.objects.get(pk=page.pk)
    materials = {row.value["title"]: list(row.value["materials"]) for row in page.services}
    assert materials["FDM 3D printing"] == ["PLA+", "PETG"]
    assert materials["Small batches"] == ["Spare parts", "Jigs", "Giveaways"]
    assert len(materials) == len(json.loads(old))
