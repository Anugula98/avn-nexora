from __future__ import annotations

from typing import Any

from django.db import models
from wagtail import blocks
from wagtail.admin.panels import FieldPanel, MultiFieldPanel
from wagtail.api import APIField
from wagtail.fields import RichTextField, StreamField
from wagtail.images.blocks import ImageBlock
from wagtail.models import Page

from editorial.blocks import (
    ColourBlock,
    NavigationGroupBlock,
    StorefrontLinkBlock,
    StorefrontSectionBlock,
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
