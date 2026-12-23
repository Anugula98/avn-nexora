from io import BytesIO

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.forms import model_to_dict
from PIL import Image

from catalog import admin as catalog_admin
from catalog.models import Category
from editorial.tests.test_home_3d import publish_home, storefront

STILL = "https://res.cloudinary.com/shop/image/upload/v1/menu/petg.webp"
STRIP = "https://res.cloudinary.com/shop/image/upload/v1/menu/turntables/petg.webp"

pytestmark = pytest.mark.django_db


def picture(width, height):
    buffer = BytesIO()
    Image.new("RGBA", (width, height)).save(buffer, "WEBP")
    return SimpleUploadedFile("strip.webp", buffer.getvalue(), "image/webp")


def form(category, files=None, **changes):
    data = {k: v for k, v in model_to_dict(category).items() if v is not None}
    return catalog_admin.CategoryAdminForm({**data, **changes}, files or {}, instance=category)


@pytest.fixture
def petg():
    Category.objects.all().delete()
    parent = Category.objects.create(name="Filaments", slug="filaments")
    return Category.objects.create(name="PETG", slug="petg", parent=parent)


def test_the_menu_gets_the_pictures_of_main_and_subcategories(client, petg):
    Category.objects.filter(pk=petg.pk).update(menu_image_url=STILL, menu_turntable_url=STRIP)
    Category.objects.filter(slug="filaments").update(menu_image_url=STILL)
    # A strip without a still is not shown: phones would have no picture.
    Category.objects.create(name="ABS", slug="abs", parent=petg.parent, menu_turntable_url=STRIP)
    site, _home = publish_home(navigation=[("group", {"label": "Shop", "href": "/shop"})])
    shop, filaments = storefront(client, site)["navigation"]
    assert shop["children"] == [filaments]
    assert filaments["menu_image"].endswith("/f_auto,q_auto,c_limit,w_472/v1/menu/petg.webp")
    assert filaments["menu_turntable"] == ""
    abs_link, petg_link = filaments["children"]
    assert (abs_link["menu_image"], abs_link["menu_turntable"]) == ("", "")
    assert "/v1/menu/turntables/petg.webp" in petg_link["menu_turntable"]


def test_the_pictures_are_optional(petg):
    assert form(petg).is_valid()


def test_a_turntable_needs_a_still_picture(petg):
    refused = form(petg, menu_turntable_url=STRIP)
    assert "menu_image_url" in refused.errors
    assert form(petg, menu_turntable_url=STRIP, menu_image_url=STILL).is_valid()


def test_only_pictures_on_an_allowed_host_are_accepted(petg):
    for address in ("https://example.com/petg.webp", "http://res.cloudinary.com/a/petg.webp"):
        assert "menu_image_url" in form(petg, menu_image_url=address).errors


def test_uploads_fill_in_the_addresses(petg, monkeypatch):
    folders = []

    def upload(file_obj, folder):
        folders.append(folder)
        return (STRIP if file_obj.image.width > 440 else STILL), "", ""

    monkeypatch.setattr(catalog_admin, "_upload_to_cloudinary", upload)
    files = {"upload_menu_image": picture(440, 396), "upload_menu_turntable": picture(4840, 396)}
    good = form(petg, files)
    assert good.is_valid(), good.errors
    good.save()
    petg.refresh_from_db()
    assert (petg.menu_image_url, petg.menu_turntable_url) == (STILL, STRIP)
    assert folders == ["categories/menu"] * 2

    # A picture of another shape is refused, and nothing is uploaded.
    wrong = form(petg, {**files, "upload_menu_turntable": picture(440, 396)})
    assert "upload_menu_turntable" in wrong.errors
    assert len(folders) == 2
