from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Q
from django.utils import timezone
from wagtail.admin.panels import FieldPanel, FieldRowPanel, MultiFieldPanel

from editorial.blocks import storefront_url

from .cloudinary_urls import (
    resized,
    srcset,
    validate_cloudinary_image,
    validate_cloudinary_video,
)


def validate_link(value):
    """Allow pages on this site (/shop) and https links. Nothing else."""
    storefront_url(value)  # the rule for every link that editors type


class BannerQuerySet(models.QuerySet):
    def live(self, now=None):
        now = now or timezone.now()
        return self.filter(
            Q(starts_at__isnull=True) | Q(starts_at__lte=now),
            Q(ends_at__isnull=True) | Q(ends_at__gt=now),
            is_active=True,
        )


class Banner(models.Model):
    class Placement(models.TextChoices):
        HERO = "hero", "Large scrolling banner (top of homepage)"
        PROMO = "promo", "Small scrolling banner (middle of homepage)"
        ANNOUNCEMENT = "announcement", "Thin message bar (top of every page)"

    class Media(models.TextChoices):
        IMAGE = "image", "Picture"
        VIDEO = "video", "Video"
        PRINTER = "printer", "Live 3D printer"

    name = models.CharField(
        "Short name",
        max_length=40,
        help_text="Shown under the large banner, for example: Value packs",
    )
    placement = models.CharField(max_length=20, choices=Placement.choices, default=Placement.HERO)
    order = models.PositiveSmallIntegerField(default=10, help_text="Lower numbers come first.")
    is_active = models.BooleanField("Show this banner", default=True)
    starts_at = models.DateTimeField("Start showing", null=True, blank=True)
    ends_at = models.DateTimeField("Stop showing", null=True, blank=True)

    title = models.CharField(
        max_length=80, help_text="Keep it under 40 characters for large banners."
    )
    text = models.CharField(max_length=200, blank=True)
    button_text = models.CharField(max_length=40, blank=True)
    button_link = models.CharField(
        max_length=300,
        blank=True,
        validators=[validate_link],
        help_text="For example /shop/value-packs/",
    )
    second_button_text = models.CharField(max_length=40, blank=True)
    second_button_link = models.CharField(max_length=300, blank=True, validators=[validate_link])

    media = models.CharField("Type", max_length=10, choices=Media.choices, default=Media.IMAGE)
    desktop_image = models.URLField(
        "Computer picture (Cloudinary link)",
        max_length=500,
        blank=True,
        validators=[validate_cloudinary_image],
        help_text="1920 x 760 px. Keep the product on the right: the text sits on the left.",
    )
    mobile_image = models.URLField(
        "Phone picture (Cloudinary link)",
        max_length=500,
        blank=True,
        validators=[validate_cloudinary_image],
        help_text="900 x 1100 px, product near the top. If empty, the computer picture is used.",
    )
    image_alt = models.CharField(
        "Picture description",
        max_length=160,
        blank=True,
        help_text="Say what the picture shows, for people who cannot see it.",
    )
    light_desktop_image = models.URLField(
        "Computer picture for light mode (Cloudinary link)",
        max_length=500,
        blank=True,
        validators=[validate_cloudinary_image],
        help_text="1920 x 760 px, light background. If empty, the banner stays dark in light mode.",
    )
    light_mobile_image = models.URLField(
        "Phone picture for light mode (Cloudinary link)",
        max_length=500,
        blank=True,
        validators=[validate_cloudinary_image],
        help_text="900 x 1100 px. If empty, the computer picture for light mode is used.",
    )
    video = models.URLField(
        "Video (Cloudinary link)",
        max_length=500,
        blank=True,
        validators=[validate_cloudinary_video],
        help_text="Short, no sound, under 10 seconds. Also add a computer picture: it shows first.",
    )

    objects = BannerQuerySet.as_manager()

    panels = [
        MultiFieldPanel(
            [
                FieldPanel("name"),
                FieldPanel("placement"),
                FieldRowPanel([FieldPanel("order"), FieldPanel("is_active")]),
                FieldRowPanel([FieldPanel("starts_at"), FieldPanel("ends_at")]),
            ],
            heading="Where and when",
        ),
        MultiFieldPanel(
            [
                FieldPanel("title"),
                FieldPanel("text"),
                FieldRowPanel([FieldPanel("button_text"), FieldPanel("button_link")]),
                FieldRowPanel([FieldPanel("second_button_text"), FieldPanel("second_button_link")]),
            ],
            heading="Text and buttons",
        ),
        MultiFieldPanel(
            [
                FieldPanel("media"),
                FieldPanel("desktop_image"),
                FieldPanel("mobile_image"),
                FieldPanel("light_desktop_image"),
                FieldPanel("light_mobile_image"),
                FieldPanel("image_alt"),
                FieldPanel("video"),
            ],
            heading="Picture or video from Cloudinary",
        ),
    ]

    class Meta:
        ordering = ["placement", "order", "pk"]
        indexes = [models.Index(fields=["placement", "is_active", "order"], name="banner_lookup")]

    def __str__(self):
        return self.name

    def clean(self):
        errors = {}
        if self.starts_at and self.ends_at and self.ends_at <= self.starts_at:
            errors["ends_at"] = "This must be later than the start."
        for text, link in (
            ("button_text", "button_link"),
            ("second_button_text", "second_button_link"),
        ):
            if bool(getattr(self, text)) != bool(getattr(self, link)):
                errors[link if getattr(self, text) else text] = (
                    "Fill in both the button text and its link."
                )
        if self.placement != self.Placement.ANNOUNCEMENT:
            if self.media != self.Media.PRINTER and not self.desktop_image:
                errors["desktop_image"] = "Add a picture for this banner."
            if self.light_desktop_image and not self.desktop_image:
                errors["desktop_image"] = "Add the picture for dark mode too."
            if self.light_mobile_image and not self.light_desktop_image:
                errors["light_desktop_image"] = "Add the computer picture for light mode too."
            if self.media == self.Media.VIDEO and not self.video:
                errors["video"] = "Add the video link."
            if self.placement == self.Placement.PROMO and self.media != self.Media.IMAGE:
                errors["media"] = "Small banners can only use a picture."
        if errors:
            raise ValidationError(errors)

    def as_dict(self):
        hero = self.placement == self.Placement.HERO
        wide = [960, 1440, 1920, 2560] if hero else [480, 720, 960, 1280]
        phone = [480, 720, 1080]
        image = None
        if self.desktop_image:
            image = {
                "src": resized(self.desktop_image, wide[1]),
                "srcset": srcset(self.desktop_image, wide),
                "mobileSrcset": srcset(self.mobile_image, phone),
                "alt": self.image_alt,
                "light": None,
            }
            if self.light_desktop_image:
                image["light"] = {
                    "src": resized(self.light_desktop_image, wide[1]),
                    "srcset": srcset(self.light_desktop_image, wide),
                    "mobileSrcset": srcset(self.light_mobile_image, phone),
                }
        buttons = [
            {"text": label, "link": link}
            for label, link in (
                (self.button_text, self.button_link),
                (self.second_button_text, self.second_button_link),
            )
            if label and link
        ]
        return {
            "id": self.pk,
            "name": self.name,
            "media": self.media,
            "title": self.title,
            "text": self.text,
            "buttons": buttons,
            "image": image,
            "video": resized(self.video, 1920) if self.media == self.Media.VIDEO else "",
        }
