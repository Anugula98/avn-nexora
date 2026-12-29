# Content (Django admin)

`cms` · Implemented

## Business purpose

Banners, menus, legal pages, blog posts and redirects.

## Design

Simple tables edited in Django admin and read through public API routes. Policy pages can show live settings such as the return period.

## Features

- Banners with dates
- Menus
- Landing and legal pages
- Blog posts
- Redirects
- Sitemap data
- Structured data

## Rules

- Only published content is public.
- A legal page shows a notice while it needs professional review.

## Screens

Shop: `/pages/[slug]`, `/legal/[slug]`, `/blog`. Django admin: pages, posts, banners, menus and redirects.

## Permissions

`accounts.manage_content`.

## Processes

[PROC-025](../../05-processes/PROCESS_CATALOG.md)

## Integrations

None.

## Testing

Publishing, legal drafts, imports and safe links.

## Known limitations

- The policy pages are not final ([PROD-073](../../PRODUCTION_LAUNCH_BLOCKERS.md#prod-073), [PROD-079](../../PRODUCTION_LAUNCH_BLOCKERS.md#prod-079)).

## Reference

This part is generated from the code by `backend/scripts/generate_reference_docs.py`.

<!-- generated:start -->

### Tables

| ID | Model | Purpose |
| --- | --- | --- |
| DB-146 | [`cms.Banner`](../../06-database/tables/cms.md#db-146--cmsbanner) | Banners with a start and end date |
| DB-147 | [`cms.NavigationItem`](../../06-database/tables/cms.md#db-147--cmsnavigationitem) | Menu items |
| DB-038 | [`cms.Page`](../../06-database/tables/cms.md#db-038--cmspage) | Landing and legal pages with a draft state |
| DB-039 | [`cms.BlogPost`](../../06-database/tables/cms.md#db-039--cmsblogpost) | Blog posts with a draft state |
| DB-148 | [`cms.RedirectRule`](../../06-database/tables/cms.md#db-148--cmsredirectrule) | Old addresses and where they lead |
| DB-153 | [`cms.AboutSettings`](../../06-database/tables/cms.md#db-153--cmsaboutsettings) | About page and contact settings |

### Functions

| Function | File | What it does |
| --- | --- | --- |
| `link_contacts` | `cms/policy_values.py` | Email addresses and Indian phone numbers in a page become links, except inside a link. |
| `fill_policy_values` | `cms/policy_values.py` | The text as customers read it. The legal name shows only where the seller allows it. |
| `policy_values` | `cms/policy_values.py` | — |
| `seed_default_legal_pages` | `cms/services.py` | Create editable legal page templates marked as requiring professional review. |
| `publish_page` | `cms/services.py` | — |
| `publish_blog_post` | `cms/services.py` | — |
| `get_public_page` | `cms/services.py` | — |
| `get_public_blog_post` | `cms/services.py` | — |
| `get_active_banners` | `cms/services.py` | — |
| `build_page_structured_data` | `cms/services.py` | Build Schema.org WebPage JSON-LD using real values only (no invented ratings/counts). |
| `build_sitemap_entries` | `cms/services.py` | — |
| `resolve_redirect` | `cms/services.py` | — |
| `get_about_payload` | `cms/services.py` | Build the public About & Contact payload from database records and site configuration. |
| `policy_pages` | `cms/wagtail_pages.py` | — |
| `policy_page` | `cms/wagtail_pages.py` | The page that decides about this policy: the live one if there are several. |
| `policy_payload` | `cms/wagtail_pages.py` | — |
| `page_picture` | `cms/wagtail_pages.py` | — |
| `about_page_payload` | `cms/wagtail_pages.py` | The About page from Wagtail, or the starting text while there is no live page. |

### API operations

| ID | Operation | Access |
| --- | --- | --- |
| [API-355](../../07-api/api-modules/cms.md#api-355--get-apiv1cmsabout) | GET `/api/v1/cms/about/` | Public |
| [API-356](../../07-api/api-modules/cms.md#api-356--get-apiv1cmsadminabout) | GET `/api/v1/cms/admin/about/` | Staff: `accounts.manage_content` |
| [API-357](../../07-api/api-modules/cms.md#api-357--put-apiv1cmsadminabout) | PUT `/api/v1/cms/admin/about/` | Staff: `accounts.manage_content` |
| [API-358](../../07-api/api-modules/cms.md#api-358--patch-apiv1cmsadminabout) | PATCH `/api/v1/cms/admin/about/` | Staff: `accounts.manage_content` |
| [API-112](../../07-api/api-modules/cms.md#api-112--get-apiv1cmsadminbanners) | GET `/api/v1/cms/admin/banners/` | Staff: `accounts.manage_content` |
| [API-113](../../07-api/api-modules/cms.md#api-113--post-apiv1cmsadminbanners) | POST `/api/v1/cms/admin/banners/` | Staff: `accounts.manage_content` |
| [API-114](../../07-api/api-modules/cms.md#api-114--get-apiv1cmsadminblog) | GET `/api/v1/cms/admin/blog/` | Staff: `accounts.manage_content` |
| [API-115](../../07-api/api-modules/cms.md#api-115--post-apiv1cmsadminblog) | POST `/api/v1/cms/admin/blog/` | Staff: `accounts.manage_content` |
| [API-116](../../07-api/api-modules/cms.md#api-116--post-apiv1cmsadminbloguuidpost_idpublish) | POST `/api/v1/cms/admin/blog/<uuid:post_id>/publish/` | Staff: `accounts.manage_content` |
| [API-117](../../07-api/api-modules/cms.md#api-117--post-apiv1cmsadminlegalseed) | POST `/api/v1/cms/admin/legal/seed/` | Staff: `accounts.manage_content` |
| [API-118](../../07-api/api-modules/cms.md#api-118--get-apiv1cmsadminnavigation) | GET `/api/v1/cms/admin/navigation/` | Staff: `accounts.manage_content` |
| [API-119](../../07-api/api-modules/cms.md#api-119--post-apiv1cmsadminnavigation) | POST `/api/v1/cms/admin/navigation/` | Staff: `accounts.manage_content` |
| [API-120](../../07-api/api-modules/cms.md#api-120--get-apiv1cmsadminpages) | GET `/api/v1/cms/admin/pages/` | Staff: `accounts.manage_content` |
| [API-121](../../07-api/api-modules/cms.md#api-121--post-apiv1cmsadminpages) | POST `/api/v1/cms/admin/pages/` | Staff: `accounts.manage_content` |
| [API-122](../../07-api/api-modules/cms.md#api-122--patch-apiv1cmsadminpagesuuidpage_id) | PATCH `/api/v1/cms/admin/pages/<uuid:page_id>/` | Staff: `accounts.manage_content` |
| [API-123](../../07-api/api-modules/cms.md#api-123--delete-apiv1cmsadminpagesuuidpage_id) | DELETE `/api/v1/cms/admin/pages/<uuid:page_id>/` | Staff: `accounts.manage_content` |
| [API-124](../../07-api/api-modules/cms.md#api-124--post-apiv1cmsadminpagesuuidpage_idpublish) | POST `/api/v1/cms/admin/pages/<uuid:page_id>/publish/` | Staff: `accounts.manage_content` |
| [API-125](../../07-api/api-modules/cms.md#api-125--get-apiv1cmsadminredirects) | GET `/api/v1/cms/admin/redirects/` | Staff: `accounts.manage_content` |
| [API-126](../../07-api/api-modules/cms.md#api-126--post-apiv1cmsadminredirects) | POST `/api/v1/cms/admin/redirects/` | Staff: `accounts.manage_content` |
| [API-127](../../07-api/api-modules/cms.md#api-127--get-apiv1cmsbanners) | GET `/api/v1/cms/banners/` | Public |
| [API-128](../../07-api/api-modules/cms.md#api-128--get-apiv1cmsblog) | GET `/api/v1/cms/blog/` | Public |
| [API-129](../../07-api/api-modules/cms.md#api-129--get-apiv1cmsblogslugslug) | GET `/api/v1/cms/blog/<slug:slug>/` | Public |
| [API-359](../../07-api/api-modules/cms.md#api-359--post-apiv1cmscontact) | POST `/api/v1/cms/contact/` | Public |
| [API-130](../../07-api/api-modules/cms.md#api-130--get-apiv1cmslegal) | GET `/api/v1/cms/legal/` | Public |
| [API-131](../../07-api/api-modules/cms.md#api-131--get-apiv1cmsnavigation) | GET `/api/v1/cms/navigation/` | Public |
| [API-132](../../07-api/api-modules/cms.md#api-132--get-apiv1cmspagesslugslug) | GET `/api/v1/cms/pages/<slug:slug>/` | Public |
| [API-133](../../07-api/api-modules/cms.md#api-133--get-apiv1cmsredirectsresolve) | GET `/api/v1/cms/redirects/resolve/` | Public |
| [API-403](../../07-api/api-modules/cms.md#api-403--get-apiv1cmsseller) | GET `/api/v1/cms/seller/` | Public |
| [API-134](../../07-api/api-modules/cms.md#api-134--get-apiv1cmssitemap) | GET `/api/v1/cms/sitemap/` | Public |

### Django admin screens

| Screen | Own actions |
| --- | --- |
| banners | — |
| navigation items | — |
| pages | — |
| blog posts | — |
| redirect rules | — |
| About Settings | — |

### Dependencies and tests

- **Uses:** [accounts](accounts.md), [audit](audit.md), [banners](banners.md), [catalog](catalog.md), [checkout](checkout.md), [common](common.md), [editorial](editorial.md), [printing](printing.md), [returns](returns.md), [support](support.md)
- **Used by:** [editorial](editorial.md)
- **Tests** in `backend/cms/tests/`: `test_about_contact.py`, `test_cms_seo_legal.py`, `test_policy_page_drafts.py`

<!-- generated:end -->
