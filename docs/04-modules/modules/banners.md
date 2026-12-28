# Home page banners (Wagtail)

`banners` · Implemented

## Business purpose

Large banners, small banners and the message bar, with dates, order and Cloudinary pictures.

## Design

One Wagtail snippet. The shop reads the live banners with the page on the server, so they are in the first response. Pictures and videos stay in Cloudinary: a banner holds only their public links, and no secret is needed.

## Features

- Large banner with a picture, a short video or the live 3D printer, a small banner, and the message above the header
- An optional second picture for light mode
- Order, start and end time, and a switch that hides a banner

## Rules

- Links may only be pages of the shop or https addresses. Pictures and videos must come from Cloudinary.
- A banner with a picture for light mode follows the theme of the shop. Without one, and with a video, it stays dark in light mode. The live 3D printer follows the theme.
- Without a live large banner, or when the request fails, the home page shows its hero. Without a live message, the announcement of the Wagtail home page shows.
- A change shows within about 90 seconds: the shop keeps the answer and the page for 30 seconds each.
- `cms.Banner` is an older table that the shop does not use.

## Screens

Shop: `/`. Staff: *Banners* in Wagtail at `/cms-admin/`.

## Permissions

Content Editor, Marketing, Admin and Super Admin add and change banners. No role deletes them.

## Processes

[PROC-025](../../05-processes/PROCESS_CATALOG.md)

## Integrations

Cloudinary for pictures and videos.

## Testing

Links, dates, order, the public address and who may edit.

## Known limitations

A role without its own Wagtail group sees only *Banners* in Wagtail, not the pages.

<!-- generated:start -->

### Tables

| ID | Model | Purpose |
| --- | --- | --- |
| DB-168 | [`banners.Banner`](../../06-database/tables/banners.md#db-168--bannersbanner) | Home page banners, edited in Wagtail |

### Functions

| Function | File | What it does |
| --- | --- | --- |
| `validate_cloudinary_image` | `banners/cloudinary_urls.py` | — |
| `validate_cloudinary_video` | `banners/cloudinary_urls.py` | — |
| `resized` | `banners/cloudinary_urls.py` | Same picture, at most `width` wide, in the best format for the browser. |
| `srcset` | `banners/cloudinary_urls.py` | — |
| `clear_cache` | `banners/wagtail_hooks.py` | — |

### API operations

| ID | Operation | Access |
| --- | --- | --- |
| [API-394](../../07-api/api-modules/banners.md#api-394--get-apibanners) | GET `/api/banners/` | Public (published content) |

### Dependencies and tests

- **Uses:** [editorial](editorial.md)
- **Used by:** [cms](cms.md), [editorial](editorial.md)
- **Tests** in `backend/banners/tests/`: `test_access.py`, `test_banners.py`

<!-- generated:end -->
