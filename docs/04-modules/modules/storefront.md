# Shop website (Next.js)

`frontend/` · Implemented

## Business purpose

Everything customers see, and a few staff pages.

## Design

Next.js App Router with TypeScript and Tailwind CSS. Catalogue and content pages are built on the server and kept for up to 60 seconds. Cart, checkout, account and staff pages run in the browser. The browser calls `/api/v1` on the shop's own address; the shop passes the call to Django, so the login cookie belongs to one address. 3D files are the exception: they go straight to the API.

Types for API paths and answers are generated from `frontend/openapi/schema.yml`. A call that does not match the server fails the type check.

## Features

- Home page from Wagtail, with 3D pictures where the device can show them
- Product listing with filters in the address, search, comparison, product pages
- Cart, wishlist, checkout and payment
- Account pages: orders, quotes, invoices, returns, uploaded models, personalised designs, wishlist, support
- Custom printing with a 3D preview, and personalised products
- Company registration and enquiries
- Blog, pages, legal pages, sitemap and robots file
- Light and dark theme

## Screens

38 pages. See the [screen catalogue](../../08-ui-ux/SCREEN_CATALOG.md).

## Permissions

The website never decides who may do something. It hides staff pages from others, and the API refuses the request anyway.

## Processes

[PROC-001](../../05-processes/PROCESS_CATALOG.md) to [PROC-006](../../05-processes/PROCESS_CATALOG.md), [PROC-009](../../05-processes/PROCESS_CATALOG.md) to [PROC-011](../../05-processes/PROCESS_CATALOG.md), [PROC-013](../../05-processes/PROCESS_CATALOG.md) to [PROC-017](../../05-processes/PROCESS_CATALOG.md), [PROC-019](../../05-processes/PROCESS_CATALOG.md), [PROC-020](../../05-processes/PROCESS_CATALOG.md).

## Integrations

Razorpay's payment window, Cloudinary pictures and the Django API.

## Testing

35 unit test files with 271 tests passed on 2026-12-17. Browser journeys run in CI on Chromium, Firefox and WebKit. See the [testing strategy](../../10-testing/TESTING_STRATEGY.md).

## Known limitations

- An unknown product address answers 200 instead of 404 ([PROD-089](../../PRODUCTION_LAUNCH_BLOCKERS.md#prod-089)).
- There are no pages for company quotes and purchase orders, warranty or support agents ([PROD-081](../../PRODUCTION_LAUNCH_BLOCKERS.md#prod-081)).
- Updates come from asking again every 10 to 30 seconds. Pushing them needs an asynchronous server first.

## Reference

| Part | Where |
| --- | --- |
| Pages | `frontend/src/app/` |
| Components | `frontend/src/components/` |
| API calls | `frontend/src/services/` |
| Generated types | `frontend/src/services/generated/schema.d.ts` |
| Visitor address passed to the API | `frontend/src/proxy.ts` |
| Security headers, rewrites | `frontend/next.config.ts` |
| Unit tests | `frontend/src/__tests__/` |
| Browser tests | `frontend/e2e/` |
