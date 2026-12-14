import pytest
from wagtail.models import Site

from editorial.models import EditorialHomePage


@pytest.mark.django_db
def test_storefront_serves_only_visible_published_sections(client):
    site = Site.objects.get(is_default_site=True)
    home = EditorialHomePage(
        title="Shop AVN Nexora",
        slug="storefront",
        body=[
            ("section", {"kind": "hero", "title": "Build your next idea", "visible": True}),
            ("section", {"kind": "promo", "title": "Hidden campaign", "visible": False}),
        ],
    )
    site.root_page.add_child(instance=home)
    home.save_revision().publish()
    home.title = "Unpublished revision"
    home.save_revision()

    response = client.get("/api/v2/cms/storefront/", HTTP_HOST=site.hostname)
    assert response.status_code == 200
    payload = response.json()
    assert payload["title"] == "Shop AVN Nexora"
    assert [section["title"] for section in payload["sections"]] == ["Build your next idea"]
    # Set by the media_master migration; staff can replace it in Django admin.
    assert "c_fill,w_1200,h_630/" in payload["shareImage"]["url"]
    assert payload["shareImage"]["url"].endswith("/avn-nexora/CMS/og-share.png")

    home.unpublish()
    assert client.get("/api/v2/cms/storefront/", HTTP_HOST=site.hostname).status_code == 404
