from datetime import timedelta

from django.core.cache import cache
from django.core.exceptions import ValidationError
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from banners.cloudinary_urls import resized
from banners.models import Banner

IMG = "https://res.cloudinary.com/demo/image/upload/v1700000000/banners/packs.jpg"
VID = "https://res.cloudinary.com/demo/video/upload/v1700000000/banners/print.mp4"


def make(**kw):
    data = {"name": "Packs", "title": "More spools", "desktop_image": IMG, **kw}
    return Banner(**data)


class LinkTests(TestCase):
    def test_resizes_and_keeps_version(self):
        self.assertEqual(
            resized(IMG, 960),
            "https://res.cloudinary.com/demo/image/upload/c_limit,w_960,f_auto,q_auto/v1700000000/banners/packs.jpg",
        )

    def test_keeps_existing_transformation_first(self):
        url = IMG.replace("upload/", "upload/c_crop,w_500/")
        self.assertIn(
            "upload/c_crop,w_500/c_limit,w_960,f_auto,q_auto/v1700000000/", resized(url, 960)
        )

    def test_file_name_with_underscore_is_not_a_transformation(self):
        url = "https://res.cloudinary.com/demo/image/upload/pla_red.jpg"
        self.assertTrue(resized(url, 960).endswith("q_auto/pla_red.jpg"))

    def test_rejects_other_hosts_and_wrong_kind(self):
        for bad in (
            "https://evil.example/demo/image/upload/a.jpg",
            "http://res.cloudinary.com/demo/image/upload/a.jpg",
            "https://res.cloudinary.com.evil.example/demo/image/upload/a.jpg",
            VID,
        ):
            with self.subTest(bad), self.assertRaises(ValidationError):
                make(desktop_image=bad).full_clean()


class BannerRules(TestCase):
    def test_valid(self):
        make(button_text="Shop", button_link="/shop/").full_clean()
        make(media="video", video=VID).full_clean()
        make(media="printer", desktop_image="").full_clean()
        make(placement="announcement", desktop_image="").full_clean()

    def test_invalid(self):
        now = timezone.now()
        for kw in (
            {"desktop_image": ""},
            {"button_text": "Shop"},
            {"button_text": "x", "button_link": "javascript:alert(1)"},
            {"button_text": "x", "button_link": "//evil.example"},
            {"media": "video"},
            {"placement": "promo", "media": "printer"},
            {"media": "printer", "desktop_image": "", "light_desktop_image": IMG},
            {"light_mobile_image": IMG},
            {"light_desktop_image": "https://evil.example/a.jpg"},
            {"starts_at": now, "ends_at": now - timedelta(days=1)},
        ):
            with self.subTest(kw), self.assertRaises(ValidationError):
                make(**kw).full_clean()


class ApiTests(TestCase):
    def setUp(self):
        cache.clear()

    def test_only_live_banners_in_order(self):
        now, day = timezone.now(), timedelta(days=1)
        make(name="second", order=2).save()
        make(name="first", order=1).save()
        make(name="off", is_active=False).save()
        make(name="future", starts_at=now + day).save()
        make(name="past", ends_at=now - day).save()
        make(name="small", placement="promo").save()
        data = self.client.get(reverse("banner-list")).json()
        self.assertEqual([b["name"] for b in data["hero"]], ["first", "second"])
        self.assertEqual([b["name"] for b in data["promo"]], ["small"])
        self.assertEqual(data["announcement"], [])
        self.assertIn("w_1920", data["hero"][0]["image"]["srcset"])

    def test_light_picture_is_optional(self):
        light = IMG.replace("packs", "packs-light")
        make(name="dark only", order=1).save()
        make(name="both", order=2, light_desktop_image=light).save()
        dark_only, both = self.client.get(reverse("banner-list")).json()["hero"]
        self.assertIsNone(dark_only["image"]["light"])
        self.assertIn("packs-light.jpg", both["image"]["light"]["src"])
        self.assertIn("w_1920", both["image"]["light"]["srcset"])
        self.assertEqual(both["image"]["light"]["mobileSrcset"], "")
        self.assertIn("packs.jpg", both["image"]["src"])

    def test_edit_shows_at_once(self):
        b = make()
        b.save()
        self.client.get(reverse("banner-list"))
        b.title = "New title"
        b.save()
        self.assertEqual(
            self.client.get(reverse("banner-list")).json()["hero"][0]["title"], "New title"
        )

    def test_post_not_allowed(self):
        self.assertEqual(self.client.post(reverse("banner-list")).status_code, 405)
