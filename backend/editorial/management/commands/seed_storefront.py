from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from wagtail.models import Site

from editorial.content_pages import POLICIES, about_values, headings_html, services_values
from editorial.models import AboutPage, EditorialHomePage, PolicyPage, ServicesPage


def link(label, href, description=""):
    return {"label": label, "href": href, "description": description}


class Command(BaseCommand):
    help = "Create an editable AVN Nexora storefront on a Wagtail site."

    def add_arguments(self, parser):
        parser.add_argument("--site-id", type=int)
        parser.add_argument(
            "--publish", action="store_true", help="Publish the new page immediately."
        )

    @transaction.atomic
    def handle(self, *args, **options):
        sites = Site.objects.select_for_update()
        site_id = options["site_id"]
        site = (
            sites.filter(pk=site_id).first()
            if site_id
            else sites.filter(is_default_site=True).first()
        )
        if not site:
            raise CommandError("Select a configured Wagtail site.")

        pages = EditorialHomePage.objects.in_site(site)
        if pages.exists():
            self.stdout.write("A storefront homepage already exists. Edit it in Wagtail.")
            return

        shop = link("Shop", "/shop")
        printing = link("Custom 3D Printing", "/custom-print")
        corporate = link("Corporate Orders", "/b2b")
        catalogue = [
            link("3D Printers", "/shop?product_type=printer", "FDM and resin hardware"),
            link("Filaments", "/shop?product_type=filament", "Materials for FDM printing"),
            link("Resin", "/shop?product_type=resin", "Photopolymer printing materials"),
            link("Accessories", "/shop?product_type=accessory", "Tools and build accessories"),
            link("Spare Parts", "/shop?product_type=spare_part", "Replacement components"),
        ]
        resources = link("Resources", "/support")
        resources["children"] = [
            link("My Quotations", "/quotes"),
            link("Support", "/support"),
            link("About Us", "/about"),
        ]

        home_link = link("Home", "/")
        brands = link("Top Brands", "/brands")
        services = link("Services", "/services")
        offered = [link("Services", "/services"), printing, corporate]

        home = EditorialHomePage(
            title="AVN Nexora",
            slug="storefront",
            subtitle="Imagine. Print. Create",
            seo_title="AVN Nexora | 3D Printing and Custom Manufacturing",
            search_description=(
                "Explore 3D printers, filament and parts or submit a custom 3D print project."
            ),
            live=False,
            announcement=[
                ("link", link("Have a project in mind? Request a 3D print quote", "/custom-print"))
            ],
            navigation=[
                ("group", home_link),
                ("group", dict(shop, children=catalogue)),
                *[("group", item) for item in catalogue],
                ("group", dict(services, children=offered)),
                ("group", brands),
                ("group", resources),
            ],
            footer=[
                ("group", dict(shop, children=[home_link, *catalogue, brands])),
                ("group", dict(services, children=offered)),
                ("group", resources),
            ],
            body=[
                (
                    "section",
                    {
                        "kind": "hero",
                        "visible": True,
                        "background": "graphite",
                        "layout": "split",
                        "eyebrow": "Imagine. Print. Create",
                        "title": "From first layer to finished part.",
                        "description": (
                            "Shop 3D printers, materials and parts, or send us your model "
                            "for a custom manufacturing quote."
                        ),
                        "external_image": "/storefront/print-head.webp",
                        "image_alt": (
                            "Editorial illustration of a print head forming a cyan prototype"
                        ),
                        "links": [
                            link("Explore the shop", "/shop"),
                            link("Start a custom print", "/custom-print"),
                        ],
                    },
                ),
                (
                    "section",
                    {
                        "kind": "categories",
                        "visible": True,
                        "title": "Shop by category",
                        "layout": "grid",
                        "background": "surface",
                        "links": catalogue,
                    },
                ),
                (
                    "section",
                    {
                        "kind": "services",
                        "visible": True,
                        "title": "Build with AVN Nexora",
                        "description": "Choose the route that fits your project.",
                        "layout": "grid",
                        "background": "muted",
                        "links": [
                            link(
                                "Custom 3D Printing",
                                "/custom-print",
                                "Upload a model and configure your print.",
                            ),
                            link(
                                "Personalised Products",
                                "/personalised",
                                "Request a design made to your requirements.",
                            ),
                            link(
                                "Corporate Orders",
                                "/b2b",
                                "Discuss quantities, purchasing and project specifications.",
                            ),
                        ],
                    },
                ),
            ],
        )
        site.root_page.add_child(instance=home)
        for slug, (title, headings) in POLICIES.items():
            home.add_child(
                instance=PolicyPage(
                    title=title, slug=slug, policy_text=headings_html(headings), live=False
                )
            )
        home.add_child(instance=AboutPage(**about_values()))
        home.add_child(instance=ServicesPage(**services_values()))
        revision = home.save_revision()
        if options["publish"]:
            revision.publish()
        status = "Published" if options["publish"] else "Created draft"
        self.stdout.write(self.style.SUCCESS(f"{status} storefront page {home.pk}."))
