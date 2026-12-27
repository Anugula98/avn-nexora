"""The admin can have an address of its own (api.avnnexora.com); its site link opens the shop."""

import pytest


@pytest.mark.django_db
def test_return_to_site_opens_the_shop(client, settings):
    settings.FRONTEND_URL = "https://shop.example.in"
    assert 'href="https://shop.example.in/"' in client.get("/admin/login/").content.decode()
