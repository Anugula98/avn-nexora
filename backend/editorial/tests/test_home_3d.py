import importlib

import pytest
from django.apps import apps
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.urls import reverse
from wagtail.models import Site

from catalog.models import Category, Model3D
from editorial.blocks import check_hex
from editorial.models import EditorialHomePage

CATEGORIES = ("section", {"kind": "categories", "title": "Shop by category"})


def publish_home(**fields):
    site = Site.objects.get(is_default_site=True)
    home = EditorialHomePage(title="Shop", slug="storefront", **fields)
    site.root_page.add_child(instance=home)
    home.save_revision().publish()
    return site, home


def storefront(client, site):
    return client.get("/api/v2/cms/storefront/", HTTP_HOST=site.hostname).json()


@pytest.mark.django_db
def test_empty_3d_fields_leave_the_fallbacks_to_the_storefront(client):
    site, _home = publish_home()
    assert storefront(client, site)["hero3d"] == {
        "title": "", "text": "", "part": "vase", "colours": [],
    }


@pytest.mark.django_db
def test_banner_fields_reach_the_storefront_and_the_pages_api(client):
    site, home = publish_home(
        hero_title="Print it",
        hero_part="gear",
        hero_colours=[("colour", {"name": "Red", "hex": "#d3262f"})],
    )
    assert storefront(client, site)["hero3d"] == {
        "title": "Print it", "text": "", "part": "gear",
        "colours": [{"name": "Red", "hex": "#d3262f"}],
    }
    page = client.get(
        f"/api/v2/cms/pages/{home.pk}/?fields=hero_title,hero_colours", HTTP_HOST=site.hostname
    ).json()
    assert page["hero_title"] == "Print it"
    assert page["hero_colours"] == [{"name": "Red", "hex": "#d3262f"}]


@pytest.mark.django_db
def test_category_settings_choose_the_home_cards_and_their_3d_models(client):
    Category.objects.all().delete()
    own = Model3D.objects.create(name="Robot", file_url="https://res.cloudinary.com/a/robot.glb")
    spools = Model3D.objects.get(built_in="spools")
    Category.objects.create(name="Filaments", slug="filaments", position=1, model_3d=spools)
    Category.objects.create(name="Robots", slug="robots", position=2, model_3d=own)
    Category.objects.create(name="Pens", slug="pens", position=3)
    Category.objects.create(name="Hidden", slug="hidden", position=4, show_on_home=False)
    site, _home = publish_home(
        body=[CATEGORIES], navigation=[("group", {"label": "Shop", "href": "/shop"})]
    )
    payload = storefront(client, site)
    section = next(item for item in payload["sections"] if item["kind"] == "categories")
    assert [(link["label"], link["model"], link["glb"]) for link in section["links"]] == [
        ("Filaments", "spools", ""), ("Robots", "", own.file_url), ("Pens", "", ""),
    ]
    # The menu still lists a category that is kept off the home page.
    assert "Hidden" in [link["label"] for link in payload["navigation"]]


@pytest.mark.django_db
def test_subcategories_get_home_cards_after_the_main_categories(client):
    Category.objects.all().delete()
    spools = Model3D.objects.get(built_in="spools")
    main = Category.objects.create(name="Filaments", slug="filaments", position=3)
    off = Category.objects.create(name="Off", slug="off", position=4, is_active=False)
    for name, position, extra in (
        ("PETG", 2, {}),
        ("PLA", 1, {"model_3d": spools}),
        ("Not on home", 3, {"show_on_home": False}),
        ("Inactive", 4, {"is_active": False}),
        ("Inside an inactive one", 5, {"parent": off}),
    ):
        slug = name.lower().replace(" ", "-")
        Category.objects.create(
            **{"name": name, "slug": slug, "position": position, "parent": main, **extra}
        )
    site, _home = publish_home(body=[CATEGORIES])
    section = next(
        item for item in storefront(client, site)["sections"] if item["kind"] == "categories"
    )
    assert [(link["label"], link["href"], link["model"]) for link in section["links"]] == [
        ("Filaments", "/categories/filaments", ""),
        ("PLA", "/categories/pla", "spools"),
        ("PETG", "/categories/petg", ""),
    ]


@pytest.mark.django_db
def test_a_thirteenth_category_is_on_the_home_page(client):
    Category.objects.all().delete()
    for n in range(1, 14):
        Category.objects.create(name=f"C{n}", slug=f"c{n}", position=n)
    site, _home = publish_home(body=[CATEGORIES])
    section = next(
        item for item in storefront(client, site)["sections"] if item["kind"] == "categories"
    )
    assert [link["label"] for link in section["links"]] == [f"C{n}" for n in range(1, 14)]


@pytest.mark.django_db
def test_existing_categories_receive_the_built_in_models():
    Category.objects.all().delete()
    Model3D.objects.all().delete()
    resins = Category.objects.create(name="Resins", slug="resins")
    other = Category.objects.create(name="Other", slug="other")
    importlib.import_module("catalog.migrations.0017_fill_3d_models").fill(apps, None)
    resins.refresh_from_db()
    other.refresh_from_db()
    assert resins.model_3d.built_in == "resin"
    assert other.model_3d is None


@pytest.mark.django_db
def test_staff_add_a_model_with_a_file_and_cannot_delete_a_built_in_one(client):
    client.force_login(get_user_model().objects.create_superuser(
        email="boss@example.com", password="pw12345!", full_name="Boss"
    ))
    add = reverse("admin:catalog_model3d_add")
    assert client.post(add, {"name": "Robot", "file_url": ""}).status_code == 200
    assert not Model3D.objects.filter(name="Robot").exists()
    client.post(add, {"name": "Robot", "file_url": "https://res.cloudinary.com/a/robot.glb"})
    robot = Model3D.objects.get(name="Robot")
    built_in = Model3D.objects.get(built_in="spools")
    assert client.get(reverse("admin:catalog_category_changelist")).status_code == 200
    for model, status in ((robot, 200), (built_in, 403)):
        url = reverse("admin:catalog_model3d_delete", args=[model.pk])
        assert client.get(url).status_code == status


def test_only_hex_colours_are_accepted():
    check_hex("#35B8D8")
    for value in ("35b8d8", "#35b8d", "red", "#35b8d8;"):
        with pytest.raises(ValidationError):
            check_hex(value)
