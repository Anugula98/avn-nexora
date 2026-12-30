# Content (Wagtail)

`editorial` · Implemented

## Business purpose

The home page, header, footer and editorial pages.

## Design

Wagtail pages with a preview and revisions. The shop reads them through a small public API.

## Features

- Home page, header, footer, announcement, 3D home section, landing pages and blog

## Rules

- Links may only use safe addresses.
- Only published pages are public. A job checks every 5 minutes for pages whose publish or expiry date has come.

## Screens

Shop: `/`, `/blog`. Staff: Wagtail at `/cms-admin/`.

## Permissions

Wagtail groups. Two-step login applies as in Django admin.

## Processes

[PROC-025](../../05-processes/PROCESS_CATALOG.md)

## Integrations

Cloudinary for pictures.

## Testing

Storefront data, publishing and the 3D section.

## Known limitations

- Two content systems exist side by side; see [technical debt](../../13-project-management/TECHNICAL_DEBT.md).

## Reference

This part is generated from the code by `backend/scripts/generate_reference_docs.py`.

<!-- generated:start -->

### Tables

| ID | Model | Purpose |
| --- | --- | --- |
| DB-149 | [`editorial.EditorialHomePage`](../../06-database/tables/editorial.md#db-149--editorialeditorialhomepage) | The home page, header and footer in Wagtail |
| DB-150 | [`editorial.EditorialPage`](../../06-database/tables/editorial.md#db-150--editorialeditorialpage) | Content pages in Wagtail |
| DB-151 | [`editorial.EditorialBlogIndexPage`](../../06-database/tables/editorial.md#db-151--editorialeditorialblogindexpage) | The blog overview in Wagtail |
| DB-152 | [`editorial.EditorialBlogPostPage`](../../06-database/tables/editorial.md#db-152--editorialeditorialblogpostpage) | Blog posts in Wagtail |
| DB-170 | [`editorial.PolicyPage`](../../06-database/tables/editorial.md#db-170--editorialpolicypage) | Shipping, Returns, Privacy, Terms and Warranty in Wagtail |
| DB-175 | [`editorial.ServicesPage`](../../06-database/tables/editorial.md#db-175--editorialservicespage) | Services, steps and pictures of the Services page in Wagtail |
| DB-176 | [`editorial.SocialSettings`](../../06-database/tables/editorial.md#db-176--editorialsocialsettings) | WhatsApp button, one row, edited in Django admin with the social media pages |
| DB-180 | [`editorial.SocialLink`](../../06-database/tables/editorial.md#db-180--editorialsociallink) | Social media pages of the shop: order, and active or not |
| DB-171 | [`editorial.AboutPage`](../../06-database/tables/editorial.md#db-171--editorialaboutpage) | Text and pictures of the About page in Wagtail |

### Functions

| Function | File | What it does |
| --- | --- | --- |
| `storefront_url` | `editorial/blocks.py` | — |
| `check_hex` | `editorial/blocks.py` | — |
| `services_values` | `editorial/content_pages.py` | SERVICES with its lists as the JSON text that a StreamField reads. |
| `headings_html` | `editorial/content_pages.py` | — |
| `text_to_html` | `editorial/content_pages.py` | A policy text from Django admin (“1. Heading”, “- item”, lines) as rich text. |
| `about_values` | `editorial/content_pages.py` | ABOUT with its lists as the JSON text that a StreamField reads. |
| `check` | `editorial/link_check.py` | — |
| `check_active_links` | `editorial/link_check.py` | Looks at every active link and notes the result next to it. Changes nothing else. |
| `social_links` | `editorial/social.py` | The active pages that show somewhere, in their order. |
| `whatsapp_link` | `editorial/social.py` | The number for wa.me and the first message, or None when there is nothing to show. |
| `safe_url` | `editorial/storefront.py` | — |
| `image_payload` | `editorial/storefront.py` | — |
| `gallery_picture` | `editorial/storefront.py` | — |
| `tile_image` | `editorial/storefront.py` | — |
| `menu_pictures` | `editorial/storefront.py` | The still and the 11-angle strip on the category's menu card, or "" where there is none. |
| `share_image` | `editorial/storefront.py` | The picture shown when a page is shared, or None when staff have not set one. |
| `populated_categories` | `editorial/storefront.py` | — |
| `serialize_links` | `editorial/storefront.py` | — |
| `editorial_sections` | `editorial/storefront.py` | — |
| `filament_types` | `editorial/storefront.py` | The filaments on sale, for the moving strip on the home page. Spool packs repeat them. |
| `dot_colour` | `editorial/storefront.py` | One of the product's colours: a bright one if it has any, and unlike the dots before it. |
| `brands_on_sale` | `editorial/storefront.py` | Brands with at least one product in the shop, for "Top brands". |
| `with_brands` | `editorial/storefront.py` | Fill "Top brands" (/brands), and leave it out while the shop sells a single brand. |
| `storefront_payload` | `editorial/storefront.py` | — |
| `published_storefront` | `editorial/storefront.py` | — |
| `published_editorial` | `editorial/storefront.py` | — |
| `published_blog` | `editorial/storefront.py` | — |
| `published_services` | `editorial/storefront.py` | — |
| `publish_scheduled_pages_task` | `editorial/tasks.py` | Publish and expire Wagtail pages whose date has come. |
| `check_social_links_task` | `editorial/tasks.py` | Opens each active social media link and notes whether its page is still there. |
| `warn_about_the_legal_name` | `editorial/wagtail_hooks.py` | — |

### Scheduled jobs

| Job | Task | Normal time (staff can change it) |
| --- | --- | --- |
| `publish-scheduled-pages` | `editorial.tasks.publish_scheduled_pages_task` | every 300 s |
| `check-social-links` | `editorial.tasks.check_social_links_task` | Mondays at 04:40 (Indian time) |

### API operations

| ID | Operation | Access |
| --- | --- | --- |
| [API-135](../../07-api/api-modules/cms-v2.md#api-135--get-apiv2cmsblog) | GET `/api/v2/cms/blog/` | Public (published content) |
| [API-136](../../07-api/api-modules/cms-v2.md#api-136--get-apiv2cmsblogslugslug) | GET `/api/v2/cms/blog/<slug:slug>/` | Public (published content) |
| [API-137](../../07-api/api-modules/cms-v2.md#api-137--get-apiv2cmsdocuments) | GET `/api/v2/cms/documents/` | Public |
| [API-138](../../07-api/api-modules/cms-v2.md#api-138--get-apiv2cmsdocumentsintpk) | GET `/api/v2/cms/documents/<int:pk>/` | Public |
| [API-139](../../07-api/api-modules/cms-v2.md#api-139--get-apiv2cmsdocumentsfind) | GET `/api/v2/cms/documents/find/` | Public |
| [API-140](../../07-api/api-modules/cms-v2.md#api-140--get-apiv2cmsimages) | GET `/api/v2/cms/images/` | Public |
| [API-141](../../07-api/api-modules/cms-v2.md#api-141--get-apiv2cmsimagesintpk) | GET `/api/v2/cms/images/<int:pk>/` | Public |
| [API-142](../../07-api/api-modules/cms-v2.md#api-142--get-apiv2cmsimagesfind) | GET `/api/v2/cms/images/find/` | Public |
| [API-143](../../07-api/api-modules/cms-v2.md#api-143--get-apiv2cmslandingslugslug) | GET `/api/v2/cms/landing/<slug:slug>/` | Public (published content) |
| [API-144](../../07-api/api-modules/cms-v2.md#api-144--get-apiv2cmspages) | GET `/api/v2/cms/pages/` | Public |
| [API-145](../../07-api/api-modules/cms-v2.md#api-145--get-apiv2cmspagesintpk) | GET `/api/v2/cms/pages/<int:pk>/` | Public |
| [API-146](../../07-api/api-modules/cms-v2.md#api-146--get-apiv2cmspagesfind) | GET `/api/v2/cms/pages/find/` | Public |
| [API-401](../../07-api/api-modules/cms-v2.md#api-401--get-apiv2cmsservices) | GET `/api/v2/cms/services/` | Public (published content) |
| [API-147](../../07-api/api-modules/cms-v2.md#api-147--get-apiv2cmsstorefront) | GET `/api/v2/cms/storefront/` | Public (published content) |

### Django admin screens

| Screen | Own actions |
| --- | --- |
| WhatsApp and social media | — |

### Commands

`python manage.py prepare_policies`, `python manage.py seed_storefront`.

### Dependencies and tests

- **Uses:** [accounts](accounts.md), [audit](audit.md), [banners](banners.md), [catalog](catalog.md), [checkout](checkout.md), [cms](cms.md), [common](common.md), [inventory](inventory.md), [media_master](media_master.md)
- **Used by:** [banners](banners.md), [checkout](checkout.md), [cms](cms.md)
- **Tests** in `backend/editorial/tests/`: `test_editor_blank_rows.py`, `test_home_3d.py`, `test_materials_we_print.py`, `test_policies_2027.py`, `test_policy_and_about_pages.py`, `test_scheduled_pages.py`, `test_services_social_menu.py`, `test_social_links.py`, `test_storefront.py`, `test_wagtail_cms.py`

<!-- generated:end -->
