"""The homepage editor must not add blank rows: they are required, so nothing could be published."""

from editorial.blocks import NavigationGroupBlock, StorefrontSectionBlock


def test_lists_that_were_never_filled_in_open_empty() -> None:
    section = StorefrontSectionBlock()
    value = section.to_python({"kind": "promo", "title": "Offers"})
    assert (len(value["links"]), len(value["products"])) == (0, 0)
    section.clean(value)

    group = NavigationGroupBlock()
    value = group.to_python({"label": "Filaments", "href": "/categories/filaments"})
    assert len(value["children"]) == 0
    group.clean(value)


def test_new_sections_and_menu_groups_start_without_rows() -> None:
    section = StorefrontSectionBlock().get_default()
    assert (len(section["links"]), len(section["products"])) == (0, 0)
    assert len(NavigationGroupBlock().get_default()["children"]) == 0


def test_filled_in_rows_are_kept() -> None:
    link = {"label": "PETG", "href": "/categories/petg-filaments"}
    section = StorefrontSectionBlock().to_python(
        {"kind": "promo", "title": "Offers", "links": [link], "products": ["pla-plus"]}
    )
    assert [item["label"] for item in section["links"]] == ["PETG"]
    assert list(section["products"]) == ["pla-plus"]
