import math
import re

from django.core.exceptions import ValidationError
from django.db.models import F
from django.db.models.lookups import IsNull
from django.http import JsonResponse
from django.utils.html import strip_tags
from django.views.decorators.http import require_safe
from wagtail.models import Site

from catalog.models import Brand, Category, Product
from catalog.serializers import ProductListSerializer
from catalog.services import public_products, search_products
from common.cloudinary_storage import editorial_image_sources, resized_image_url
from editorial.blocks import storefront_url
from editorial.fields import StreamValues
from editorial.models import (
    EditorialBlogPostPage,
    EditorialHomePage,
    EditorialPage,
    ServicesPage,
)
from inventory.services import get_stock_status_map
from media_master.library import main_link
from media_master.models import MediaLink


def safe_url(value):
    try:
        return storefront_url(value or "")
    except ValidationError:
        return ""


def image_payload(image, external="", alt=""):
    if image:
        renditions = image.get_renditions("width-480", "width-960", "width-1440")
        large = renditions["width-1440"]
        return {
            "src": large.url,
            "srcSet": [dict(src=item.url, width=item.width) for item in renditions.values()],
            "width": large.width,
            "height": large.height,
            "alt": image.contextual_alt_text,
        }
    if src := safe_url(external):
        sources = editorial_image_sources(src, (480, 960, 1440))
        return {"src": sources[-1]["src"] if sources else src, "alt": alt, "srcSet": sources}
    return None


def gallery_picture(image):
    renditions = image.get_renditions("width-480", "width-960")
    small, large = renditions["width-480"], renditions["width-960"]
    return {
        "src": large.url,
        "srcset": f"{small.url} {small.width}w, {large.url} {large.width}w",
        "alt": image.contextual_alt_text or "",
    }


def tile_image(url):
    return resized_image_url(url, "c_fill,w_480,h_480") or url


def menu_pictures(category):
    """The still and the 11-angle strip on the category's menu card, or "" where there is none."""
    still, strip = category.menu_image_url, category.menu_turntable_url
    if not still:
        return {"menu_image": "", "menu_turntable": ""}
    return {
        "menu_image": resized_image_url(still, "c_limit,w_472") or still,
        "menu_turntable": resized_image_url(strip, "c_limit,w_4840") or strip,
    }


def share_image():
    """The picture shown when a page is shared, or None when staff have not set one."""
    link = main_link(site_slot=MediaLink.SLOT_SHARE_IMAGE)
    if link is None:
        return None
    return {
        "url": resized_image_url(link.image_url, "c_fill,w_1200,h_630") or link.image_url,
        "width": 1200,
        "height": 630,
        "alt": link.alt_text or link.media_asset.alt_text or link.media_asset.name,
    }


def populated_categories():
    products = Product.objects.filter(is_active=True, category__is_active=True, is_demo=False)
    category_ids = set(products.order_by().values_list("category_id", flat=True).distinct())
    categories = {
        item["id"]: item
        for item in Category.objects.filter(is_active=True).values("id", "slug", "parent")
    }
    pending = list(category_ids)
    while pending:
        category = categories.get(pending.pop())
        if category and (parent := category["parent"]) and parent not in category_ids:
            category_ids.add(parent)
            pending.append(parent)
    return {categories[pk]["slug"] for pk in category_ids if pk in categories}


def serialize_links(values, categories):
    links = []
    for value in values:
        if value.get("category") and value["category"] not in categories:
            continue
        href = safe_url(value["href"])
        children = serialize_links(value.get("children", []), categories)
        if href:
            links.append(
                {
                    "label": value["label"],
                    "href": href,
                    "description": value.get("description", ""),
                    "children": children,
                }
            )
    return links


def editorial_sections(page, categories=None, by_slug=None):
    categories = categories or set()
    by_slug = by_slug or {}
    sections = []
    for block in page.body:
        value = block.value
        if block.block_type == "section" and value["visible"]:
            section = {
                key: value[key]
                for key in (
                    "kind",
                    "title",
                    "eyebrow",
                    "description",
                    "background",
                    "layout",
                )
            }
            section.update(
                id=block.id,
                image=image_payload(value["image"], value["external_image"], value["image_alt"]),
                mobileImage=image_payload(value["mobile_image"]),
                links=serialize_links(value["links"], categories),
                products=[
                    by_slug[slug] for slug in dict.fromkeys(value["products"]) if slug in by_slug
                ],
            )
            sections.append(section)
        elif block.block_type == "heading":
            sections.append({"id": block.id, "kind": "text", "title": value})
        elif block.block_type == "paragraph":
            sections.append(
                {
                    "id": block.id,
                    "kind": "text",
                    "description": strip_tags(value.source),
                }
            )
        elif block.block_type == "image":
            sections.append({"id": block.id, "kind": "text", "image": image_payload(value)})
        elif block.block_type == "cta" and (href := safe_url(value["url"])):
            sections.append(
                {
                    "id": block.id,
                    "kind": "text",
                    "links": [{"label": value["label"], "href": href}],
                }
            )
    return sections


def filament_types():
    """The filaments on sale, for the moving strip on the home page. Spool packs repeat them."""
    products = (
        Product.objects.filter(
            product_type=Product.TYPE_FILAMENT,
            is_active=True,
            is_demo=False,
            is_bundle=False,
            category__is_active=True,
        )
        .exclude(name__iregex=r"(^|[^A-Za-z0-9])packs?([^A-Za-z0-9]|$)")
        .select_related("brand", "category")
        .prefetch_related("variants")
        .order_by("category__position", "category__name", "name")[:24]
    )
    rows, used = [], []
    for product in products:
        label = product.name.replace(product.brand.name, "")
        label = " ".join(re.sub(r"\bfilament\b", "", label, flags=re.IGNORECASE).split())
        colours = [
            variant.colour_hex
            for variant in product.variants.all()
            if variant.is_active and re.fullmatch(r"#[0-9a-fA-F]{6}", variant.colour_hex or "")
        ]
        rows.append(
            {
                "label": label or product.name,
                "href": f"/categories/{product.category.slug}",
                "hex": dot_colour(colours, used),
            }
        )
    return rows


def dot_colour(colours, used):
    """One of the product's colours: a bright one if it has any, and unlike the dots before it."""
    if not colours:
        return ""

    def channels(value):
        return [int(value[at : at + 2], 16) for at in (1, 3, 5)]

    def brightness(value):
        return max(channels(value)) - min(channels(value))

    def newness(value):
        return min((math.dist(channels(value), channels(other)) for other in used), default=0)

    bright = [value for value in colours if brightness(value) > 90]
    best = max(bright or colours, key=lambda value: (newness(value), brightness(value)))
    used.append(best)
    return best


def brands_on_sale():
    """Brands with at least one product in the shop, for "Top brands"."""
    ids = public_products().order_by().values_list("brand_id", flat=True).distinct()
    return [
        {
            "label": brand.name,
            "href": f"/shop?brand={brand.slug}",
            "description": brand.description,
            "image_url": resized_image_url(brand.logo_url, "c_limit,w_320") or brand.logo_url,
            "children": [],
        }
        for brand in Brand.objects.filter(is_active=True, pk__in=ids).order_by("name")
    ]


def with_brands(links, brands):
    """Fill "Top brands" (/brands), and leave it out while the shop sells a single brand."""
    shown = []
    for item in links:
        if item["href"] == "/brands" and len(brands) < 2:
            continue
        children = with_brands(item["children"], brands)
        shown.append({**item, "children": children})
    return shown


def storefront_payload(home, request):
    categories = populated_categories()
    selected = {
        slug
        for block in home.body
        if block.block_type == "section" and block.value["visible"]
        for slug in block.value["products"]
    }
    selected_products = (
        list(search_products({}).filter(slug__in=selected, is_demo=False)) if selected else []
    )
    featured_products = list(
        search_products({}).filter(is_featured=True, is_demo=False).exclude(slug__in=selected)[:8]
    )
    all_products = selected_products + featured_products
    stock_map = get_stock_status_map([v.pk for p in all_products for v in p.variants.all()])
    serialized = ProductListSerializer(
        all_products,
        many=True,
        context={"request": request, "stock_map": stock_map},
    ).data
    by_slug = {p["slug"]: p for p in serialized}
    featured_serialized = [
        by_slug[p.slug]
        for p in search_products({}).filter(is_featured=True, is_demo=False)[:8]
        if p.slug in by_slug
    ]

    sections = editorial_sections(home, categories, by_slug)

    active_categories = list(
        Category.objects.filter(is_active=True, parent__isnull=True)
        .prefetch_related("children")
        .order_by("position", "name")[:12]
    )
    dynamic_category_links = [
        {
            "label": cat.name,
            "href": f"/categories/{cat.slug}",
            "description": cat.description or "",
            "image_url": tile_image(cat.image_url),
            **menu_pictures(cat),
            "children": [
                {
                    "label": child.name,
                    "href": f"/categories/{child.slug}",
                    "description": child.description or "",
                    **menu_pictures(child),
                    "children": [],
                }
                for child in sorted(
                    (c for c in cat.children.all() if c.is_active),
                    key=lambda c: (c.position, c.name),
                )
            ],
        }
        for cat in active_categories
    ]
    # Main categories first, then subcategories. A subcategory goes with its main category.
    home_categories = (
        Category.objects.filter(is_active=True, show_on_home=True)
        .exclude(parent__is_active=False)
        .select_related("model_3d")
        .order_by(IsNull(F("parent"), True).desc(), "position", "name")[:24]
    )
    home_category_links = [
        {
            "label": cat.name,
            "href": f"/categories/{cat.slug}",
            "description": cat.description or "",
            "image_url": tile_image(cat.image_url),
            "picture": resized_image_url(cat.image_url, "c_limit,w_1080") or cat.image_url,
            **menu_pictures(cat),
            "children": [],
            "model": cat.model_3d.built_in if cat.model_3d else "",
            "glb": cat.model_3d.file_url if cat.model_3d else "",
        }
        for cat in home_categories
    ]
    if dynamic_category_links:
        for section in sections:
            if section.get("kind") == "categories" or (
                (section.get("title") or "").strip().lower() == "shop by category"
            ):
                section["links"] = home_category_links

    if featured_serialized:
        attached = False
        for section in sections:
            if section.get("kind") == "products" and not section.get("products"):
                section["products"] = featured_serialized
                attached = True
                break
        if not attached:
            sections.append(
                {
                    "id": "featured-products",
                    "kind": "products",
                    "eyebrow": "Featured",
                    "title": "Featured Products",
                    "description": "Highlighted hardware, materials, and accessories.",
                    "background": "surface",
                    "layout": "grid",
                    "products": featured_serialized,
                    "links": [{"label": "View all products", "href": "/shop"}],
                }
            )

    brands = brands_on_sale()
    navigation = with_brands(
        serialize_links((item.value for item in home.navigation), categories), brands
    )
    navigation = [
        {**item, "children": item["children"] or brands} if item["href"] == "/brands" else item
        for item in navigation
    ]
    if dynamic_category_links:
        non_category_nav = []
        for item in navigation:
            if item["href"].startswith("/categories/") or item["href"].startswith(
                "/shop?product_type="
            ):
                continue
            if item["href"] == "/shop":
                item = {**item, "children": dynamic_category_links}
            non_category_nav.append(item)
        shop_idx = next(
            (i + 1 for i, item in enumerate(non_category_nav) if item["href"] == "/shop"),
            0,
        )
        navigation = (
            non_category_nav[:shop_idx] + dynamic_category_links + non_category_nav[shop_idx:]
        )

    site = Site.find_for_request(request)
    if site:
        extra_resources = [
            {
                "label": page.title,
                "href": f"/guides/{page.slug}",
                "description": page.intro or "",
                "children": [],
            }
            for page in EditorialPage.objects.in_site(site).live().public().order_by("title")[:6]
        ]
        if extra_resources:
            for item in navigation:
                if item["href"] == "/support":
                    existing_hrefs = {c["href"] for c in item.get("children", [])}
                    item["children"] = list(item.get("children", [])) + [
                        res for res in extra_resources if res["href"] not in existing_hrefs
                    ]

    return {
        "title": home.title,
        "subtitle": home.subtitle,
        "description": strip_tags(home.hero_body),
        "seoTitle": home.seo_title,
        "seoDescription": home.search_description,
        "shareImage": share_image(),
        "hero3d": {
            "title": home.hero_title,
            "text": home.hero_text,
            "part": home.hero_part,
            "colours": StreamValues().to_representation(home.hero_colours),
        },
        "sections": sections,
        "filaments": filament_types(),
        "productTypes": sorted(
            set(public_products().order_by().values_list("product_type", flat=True))
        ),
        "announcement": serialize_links((item.value for item in home.announcement), categories),
        "navigation": navigation,
        "footer": with_brands(
            serialize_links((item.value for item in home.footer), categories), brands
        ),
        "brands": brands,
    }


@require_safe
def published_storefront(request):
    site = Site.find_for_request(request)
    home = None
    if site:
        pages = EditorialHomePage.objects.in_site(site).live().public()
        home = pages.filter(pk=site.root_page_id).first() or pages.order_by("depth", "path").first()
    if home is None:
        return JsonResponse({"detail": "A storefront homepage has not been published."}, status=404)
    return JsonResponse(storefront_payload(home, request))


@require_safe
def published_editorial(request, slug, blog=False):
    site = Site.find_for_request(request)
    model = EditorialBlogPostPage if blog else EditorialPage
    page = (
        model.objects.in_site(site).live().public().filter(slug=slug).order_by("path").first()
        if site
        else None
    )
    if page is None:
        return JsonResponse({"detail": "Page not found."}, status=404)
    return JsonResponse(
        {
            "title": page.title,
            "intro": page.intro,
            "seoTitle": page.seo_title,
            "seoDescription": page.search_description,
            "sections": editorial_sections(page),
        }
    )


@require_safe
def published_blog(request):
    site = Site.find_for_request(request)
    rows = []
    if site:
        rows = list(
            EditorialBlogPostPage.objects.in_site(site)
            .live()
            .public()
            .order_by("-published_date", "pk")
            .values("title", "slug", "intro", "published_date")[:60]
        )
    return JsonResponse({"items": rows})


@require_safe
def published_services(request):
    from cms.wagtail_pages import page_picture

    page = ServicesPage.objects.live().public().first()
    if page is None:
        return JsonResponse({"detail": "Page not found."}, status=404)
    return JsonResponse(
        {
            "title": page.title,
            "seoTitle": page.seo_title,
            "seoDescription": page.search_description,
            "heroTitle": page.hero_title,
            "heroText": page.hero_text,
            "heroPicture": page_picture(page.hero_picture, page.hero_picture_alt),
            "services": [
                {
                    "title": block.value["title"],
                    "text": block.value["text"],
                    "link_label": block.value["link_label"],
                    "href": block.value["href"],
                    "picture": page_picture(block.value["picture"], ""),
                    "materials": list(block.value["materials"]),
                    # None where staff have deleted the image since.
                    "pictures": [
                        gallery_picture(image) for image in block.value["pictures"] if image
                    ],
                }
                for block in page.services
                if block.value["visible"]
            ],
            "steps": [
                {"title": block.value["title"], "text": block.value["text"]}
                for block in page.steps
            ],
        }
    )
