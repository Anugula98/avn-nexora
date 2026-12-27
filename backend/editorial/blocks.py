import re
from urllib.parse import urlsplit

from django.core.exceptions import ValidationError
from wagtail import blocks
from wagtail.images.blocks import ImageBlock


def storefront_url(value: str) -> str:
    value = value.strip()
    if not value:
        return ""
    if "\\" in value or any(ord(char) < 32 for char in value):
        raise ValidationError("Use a relative storefront path or a secure HTTPS URL.")
    try:
        parts = urlsplit(value)
    except ValueError as exc:
        raise ValidationError("Enter a valid URL.") from exc
    if value.startswith("/") and not value.startswith("//"):
        return value
    if parts.scheme == "https" and parts.hostname and not parts.username and not parts.password:
        return value
    raise ValidationError("Use a relative storefront path or a secure HTTPS URL.")


class StorefrontLinkBlock(blocks.StructBlock):
    label = blocks.CharBlock(max_length=80)
    href = blocks.CharBlock(max_length=400, validators=[storefront_url])
    description = blocks.CharBlock(max_length=180, required=False)
    category = blocks.RegexBlock(
        regex=r"^[a-z0-9_-]+$",
        max_length=80,
        required=False,
        help_text="Optional catalog category slug. Hides this entry when the category is empty.",
    )


# default=[] on every optional list: without it Wagtail opens an empty list with one blank row,
# and the page cannot be published until someone deletes it.
class NavigationGroupBlock(StorefrontLinkBlock):
    children = blocks.ListBlock(StorefrontLinkBlock(), required=False, max_num=16, default=[])


SECTION_KINDS = [
    ("hero", "Hero banner"),
    ("trust", "Customer trust indicators"),
    ("categories", "Shop by category"),
    ("featured", "Featured products"),
    ("best_sellers", "Best sellers"),
    ("new_arrivals", "New arrivals"),
    ("trending", "Trending products"),
    ("materials", "Shop by material"),
    ("colours", "Shop by filament colour"),
    ("brands", "Shop by brand"),
    ("promo", "Promotional campaign"),
    ("services", "Custom manufacturing services"),
    ("personalised", "Personalised products"),
    ("statues", "Statues and idols"),
    ("corporate", "Corporate and bulk orders"),
    ("portfolio", "Manufacturing portfolio"),
    ("reviews", "Customer reviews"),
    ("articles", "Educational articles"),
    ("videos", "Videos"),
    ("newsletter", "Newsletter sign-up link"),
]


class StorefrontSectionBlock(blocks.StructBlock):
    kind = blocks.ChoiceBlock(choices=SECTION_KINDS)
    visible = blocks.BooleanBlock(default=True, required=False)
    eyebrow = blocks.CharBlock(max_length=80, required=False)
    title = blocks.CharBlock(max_length=150)
    description = blocks.TextBlock(max_length=700, required=False)
    image = ImageBlock(required=False)
    mobile_image = ImageBlock(required=False)
    external_image = blocks.CharBlock(
        max_length=400,
        required=False,
        validators=[storefront_url],
        help_text="Optional public Cloudinary URL or site asset path.",
    )
    image_alt = blocks.CharBlock(max_length=200, required=False)
    links = blocks.ListBlock(StorefrontLinkBlock(), required=False, max_num=16, default=[])
    products = blocks.ListBlock(
        blocks.RegexBlock(regex=r"^[a-z0-9_-]+$", max_length=200, label="Product slug"),
        required=False,
        max_num=12,
        default=[],
    )
    background = blocks.ChoiceBlock(
        choices=[("surface", "Surface"), ("muted", "Muted"), ("graphite", "Graphite")],
        default="surface",
    )
    layout = blocks.ChoiceBlock(
        choices=[("grid", "Grid"), ("split", "Split"), ("stack", "Stack")],
        default="grid",
    )

    class Meta:
        icon = "placeholder"
        label = "Storefront section"


def check_hex(value: str) -> None:
    if not re.fullmatch(r"#[0-9a-fA-F]{6}", value):
        raise ValidationError("Enter a colour like #35b8d8.")


class ColourBlock(blocks.StructBlock):
    name = blocks.CharBlock(max_length=40)
    hex = blocks.CharBlock(max_length=7, validators=[check_hex], help_text="For example #35b8d8")

    class Meta:
        icon = "view"
