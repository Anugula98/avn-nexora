from __future__ import annotations

import re
from typing import Any

from django.core.exceptions import ValidationError
from django.db import models
from wagtail import blocks
from wagtail.admin.panels import FieldPanel, MultiFieldPanel
from wagtail.api import APIField
from wagtail.contrib.settings.models import BaseGenericSetting, register_setting
from wagtail.fields import RichTextField, StreamField
from wagtail.images.blocks import ImageBlock
from wagtail.models import Page

from banners.cloudinary_urls import validate_cloudinary_image
from checkout.models import PHONE_VALIDATOR
from editorial.blocks import (
    ColourBlock,
    NavigationGroupBlock,
    StorefrontLinkBlock,
    StorefrontSectionBlock,
    storefront_url,
)
from editorial.fields import StreamValues


class CallToActionBlock(blocks.StructBlock):
    label = blocks.CharBlock(max_length=80)
    url = blocks.CharBlock(max_length=255)
    style = blocks.ChoiceBlock(
        choices=[("primary", "Primary"), ("secondary", "Secondary")],
        default="primary",
    )

    class Meta:
        icon = "link"
        label = "Call to Action"


class EditorialStreamBlock(blocks.StreamBlock):
    heading = blocks.CharBlock(form_classname="title", icon="title")
    paragraph = blocks.RichTextBlock(icon="pilcrow")
    image = ImageBlock(icon="image")
    cta = CallToActionBlock()


class HomeStreamBlock(EditorialStreamBlock):
    section = StorefrontSectionBlock()


class EditorialHomePage(Page):
    class Part(models.TextChoices):
        VASE = "vase", "Twisted vase"
        GEAR = "gear", "Helical gear"
        LAMP = "lamp", "Lampshade"

    template = "editorial/preview.html"
    subtitle: Any = models.CharField(max_length=255, blank=True)
    hero_body = RichTextField(blank=True)
    body = StreamField(HomeStreamBlock(), blank=True, use_json_field=True)
    announcement = StreamField(
        [("link", StorefrontLinkBlock())], blank=True, max_num=1, use_json_field=True,
    )
    navigation = StreamField(
        [("group", NavigationGroupBlock())], blank=True, max_num=16, use_json_field=True,
    )
    footer = StreamField(
        [("group", NavigationGroupBlock())], blank=True, max_num=8, use_json_field=True,
    )
    # 3D banner. All optional: the storefront falls back to the hero section in `body`.
    hero_title: Any = models.CharField(
        "headline", max_length=90, blank=True,
        help_text="Leave empty to use the title of the hero section in the body.",
    )
    hero_text: Any = models.CharField(
        "text", max_length=220, blank=True,
        help_text="Leave empty to use the description of the hero section in the body.",
    )
    hero_part: Any = models.CharField(
        "part being printed", max_length=10, choices=Part.choices, default=Part.VASE,
    )
    hero_colours = StreamField(
        [("colour", ColourBlock())], blank=True, max_num=8, use_json_field=True,
        verbose_name="filament colours",
        help_text="Leave empty to use the standard six colours.",
    )

    content_panels = Page.content_panels + [
        MultiFieldPanel(
            [
                FieldPanel("hero_title"),
                FieldPanel("hero_text"),
                FieldPanel("hero_part"),
                FieldPanel("hero_colours"),
            ],
            heading="3D printer banner",
        ),
        FieldPanel("subtitle"),
        FieldPanel("hero_body"),
        FieldPanel("body"),
        FieldPanel("announcement"),
        FieldPanel("navigation"),
        FieldPanel("footer"),
    ]

    api_fields = [
        APIField("subtitle"),
        APIField("hero_body"),
        APIField("body"),
        APIField("hero_title"),
        APIField("hero_text"),
        APIField("hero_part"),
        APIField("hero_colours", serializer=StreamValues()),
    ]

    def get_context(self, request, *args, **kwargs):
        from editorial.storefront import storefront_payload

        context = super().get_context(request, *args, **kwargs)
        context["storefront"] = storefront_payload(self, request)
        return context


class EditorialPage(Page):
    template = "editorial/preview.html"
    intro: Any = models.CharField(max_length=320, blank=True)
    body = StreamField(EditorialStreamBlock(), blank=True, use_json_field=True)

    content_panels = Page.content_panels + [
        FieldPanel("intro"),
        FieldPanel("body"),
    ]

    api_fields = [
        APIField("intro"),
        APIField("body"),
    ]


class EditorialBlogIndexPage(Page):
    template = "editorial/preview.html"
    intro = RichTextField(blank=True)

    content_panels = Page.content_panels + [
        FieldPanel("intro"),
    ]

    api_fields = [
        APIField("intro"),
    ]

    subpage_types = ["editorial.EditorialBlogPostPage"]


class EditorialBlogPostPage(Page):
    template = "editorial/preview.html"
    published_date: Any = models.DateField("Post date")
    intro: Any = models.CharField(max_length=250, blank=True)
    body = StreamField(EditorialStreamBlock(), blank=True, use_json_field=True)

    content_panels = Page.content_panels + [
        FieldPanel("published_date"),
        FieldPanel("intro"),
        FieldPanel("body"),
    ]

    api_fields = [
        APIField("published_date"),
        APIField("intro"),
        APIField("body"),
    ]

    parent_page_types = ["editorial.EditorialBlogIndexPage"]


POLICY_FEATURES = ["h2", "h3", "bold", "italic", "ol", "ul", "link", "hr"]
HANDLE_HELP = "The name, such as @avnnexora, or the full link."
PICTURE_HELP = "A Cloudinary picture link. Leave empty to use the shop's own picture."


class PolicyPage(Page):
    """A policy at /legal/<slug>. The shop links it only while it is live."""

    template = "editorial/preview.html"
    policy_text = RichTextField(
        "text",
        blank=True,
        features=POLICY_FEATURES,
        help_text=(
            "Replace everything in [square brackets] and have it checked before you publish. "
            "These show the current details of the seller: {{company_name}}, {{legal_name}}, "
            "{{company_email}}, {{company_phone}}, {{company_address}} and {{support_hours}}. "
            "{{return_window_days}}, {{upload_retention_days}} and {{warranty_shipping}} show the "
            "current setting from Django admin."
        ),
    )

    content_panels = Page.content_panels + [FieldPanel("policy_text")]
    parent_page_types = ["editorial.EditorialHomePage"]
    subpage_types: list[str] = []


MOST_PICTURES = 30


class ServiceBlock(blocks.StructBlock):
    title = blocks.CharBlock(max_length=60)
    text = blocks.CharBlock(max_length=180)
    link_label = blocks.CharBlock(max_length=40)
    href = blocks.CharBlock(max_length=300, validators=[storefront_url])
    picture = blocks.CharBlock(
        max_length=500, required=False, validators=[validate_cloudinary_image],
        help_text=PICTURE_HELP,
    )

    class Meta:
        icon = "link"


class OfferedServiceBlock(blocks.StructBlock):
    visible = blocks.BooleanBlock(
        default=True, required=False, label="Active",
        help_text="Ticked: the shop shows this service. Not ticked: it stays here, hidden.",
    )
    title = blocks.CharBlock(max_length=60)
    text = blocks.TextBlock(
        max_length=900, rows=5, help_text="An empty line starts a new paragraph."
    )
    materials = blocks.ListBlock(
        blocks.CharBlock(max_length=40), required=False, max_num=8, default=[],
        help_text="Short labels under the text, such as PLA or PETG.",
    )
    pictures = blocks.ListBlock(
        ImageBlock(), required=False, max_num=MOST_PICTURES, default=[], label="Our prints",
        help_text=(
            f"Up to {MOST_PICTURES} photos, in a row that scrolls sideways. Use photos of parts "
            "that you made, not pictures from other shops: customers take these as your work. "
            "Describe each part in the alt text."
        ),
    )
    link_label = blocks.CharBlock(max_length=40)
    href = blocks.CharBlock(max_length=300, validators=[storefront_url])
    picture = blocks.CharBlock(
        max_length=500, required=False, validators=[validate_cloudinary_image],
        help_text="A Cloudinary picture link. The shop shows it while there are no photos above.",
    )

    class Meta:
        icon = "cog"
        label_format = "{title}"


class StepBlock(blocks.StructBlock):
    title = blocks.CharBlock(max_length=60)
    text = blocks.CharBlock(max_length=200)

    class Meta:
        icon = "list-ol"


class ServicesPage(Page):
    """The text and pictures of /services."""

    template = "editorial/preview.html"
    hero_title: Any = models.CharField("headline", max_length=90)
    hero_text: Any = models.CharField("text", max_length=300, blank=True)
    hero_picture: Any = models.CharField(
        "picture", max_length=500, blank=True, validators=[validate_cloudinary_image],
        help_text=PICTURE_HELP,
    )
    hero_picture_alt: Any = models.CharField("what the picture shows", max_length=160, blank=True)
    services = StreamField(
        [("service", OfferedServiceBlock())], blank=True, max_num=20, collapsed=True,
        use_json_field=True,
    )
    steps = StreamField([("step", StepBlock())], blank=True, max_num=6, use_json_field=True)

    content_panels = Page.content_panels + [
        MultiFieldPanel(
            [
                FieldPanel("hero_title"),
                FieldPanel("hero_text"),
                FieldPanel("hero_picture"),
                FieldPanel("hero_picture_alt"),
            ],
            heading="Top of the page",
        ),
        FieldPanel("services"),
        FieldPanel("steps", heading="How it works"),
    ]
    parent_page_types = ["editorial.EditorialHomePage"]
    subpage_types: list[str] = []
    max_count = 1


SOCIAL_NETWORKS = {
    "instagram": ("Instagram", "https://www.instagram.com/{}"),
    "youtube": ("YouTube", "https://www.youtube.com/@{}"),
    "facebook": ("Facebook", "https://www.facebook.com/{}"),
    "linkedin": ("LinkedIn", "https://www.linkedin.com/company/{}"),
    "x": ("X", "https://x.com/{}"),
}


@register_setting(icon="group", order=100)
class SocialSettings(BaseGenericSetting):
    """WhatsApp and the social media pages. The shop shows only what is filled in."""

    whatsapp_visible: Any = models.BooleanField(
        "show the WhatsApp button", default=True,
        help_text="A round button at the bottom of every shop page.",
    )
    whatsapp_number: Any = models.CharField(
        "WhatsApp number", max_length=20, blank=True, validators=[PHONE_VALIDATOR],
        help_text="Leave empty to use the mobile number of the seller (Dashboard, Seller, Edit).",
    )
    whatsapp_message: Any = models.CharField(
        "first message", max_length=200, blank=True, default="Hi AVN Nexora, I have a question.",
        help_text="Already typed when a customer opens the chat. They can change it.",
    )
    instagram: Any = models.CharField(max_length=200, blank=True, help_text=HANDLE_HELP)
    youtube: Any = models.CharField(
        "YouTube", max_length=200, blank=True,
        help_text=f"{HANDLE_HELP} The link opens the channel with YouTube's Subscribe question.",
    )
    facebook: Any = models.CharField(max_length=200, blank=True, help_text=HANDLE_HELP)
    linkedin: Any = models.CharField(
        "LinkedIn", max_length=200, blank=True,
        help_text="The company name in its address, or the full link.",
    )
    x: Any = models.CharField("X", max_length=200, blank=True, help_text=HANDLE_HELP)

    panels = [
        MultiFieldPanel(
            [
                FieldPanel("whatsapp_visible"),
                FieldPanel("whatsapp_number"),
                FieldPanel("whatsapp_message"),
            ],
            heading="WhatsApp",
        ),
        MultiFieldPanel([FieldPanel(name) for name in SOCIAL_NETWORKS], heading="Social media"),
    ]

    class Meta:
        verbose_name = "WhatsApp and social media"

    def clean(self) -> None:
        super().clean()
        errors = {}
        for name, (label, address) in SOCIAL_NETWORKS.items():
            value = getattr(self, name).strip()
            handle = value.removeprefix("@")
            if re.fullmatch(r"[\w.-]+", handle) and "." not in handle.rstrip(".")[-4:]:
                value = address.format(handle)
            elif value and not value.startswith("https://"):
                errors[name] = f"Enter the {label} name, such as @avnnexora, or its https:// link."
            setattr(self, name, value)
        if errors:
            raise ValidationError(errors)


class AboutPage(Page):
    """The text and pictures of /about. Contact details are in the seller."""

    template = "editorial/preview.html"
    hero_title: Any = models.CharField("headline", max_length=90)
    hero_text: Any = models.CharField("text", max_length=300, blank=True)
    hero_picture: Any = models.CharField(
        "picture", max_length=500, blank=True, validators=[validate_cloudinary_image],
        help_text=PICTURE_HELP,
    )
    hero_picture_alt: Any = models.CharField("what the picture shows", max_length=160, blank=True)
    who_title: Any = models.CharField("heading", max_length=90, blank=True)
    who_text = RichTextField("text", blank=True, features=["bold", "italic", "link", "ul", "ol"])
    who_picture: Any = models.CharField(
        "picture", max_length=500, blank=True, validators=[validate_cloudinary_image],
        help_text=PICTURE_HELP,
    )
    who_picture_alt: Any = models.CharField("what the picture shows", max_length=160, blank=True)
    points = StreamField(
        [("point", blocks.CharBlock(max_length=140))], blank=True, max_num=6, use_json_field=True,
    )
    services = StreamField(
        [("service", ServiceBlock())], blank=True, max_num=6, use_json_field=True,
    )

    content_panels = Page.content_panels + [
        MultiFieldPanel(
            [
                FieldPanel("hero_title"),
                FieldPanel("hero_text"),
                FieldPanel("hero_picture"),
                FieldPanel("hero_picture_alt"),
            ],
            heading="Top of the page",
        ),
        MultiFieldPanel(
            [
                FieldPanel("who_title"),
                FieldPanel("who_text"),
                FieldPanel("points"),
                FieldPanel("who_picture"),
                FieldPanel("who_picture_alt"),
            ],
            heading="Who we are",
        ),
        FieldPanel("services", heading="What we do"),
    ]
    parent_page_types = ["editorial.EditorialHomePage"]
    subpage_types: list[str] = []
    max_count = 1
