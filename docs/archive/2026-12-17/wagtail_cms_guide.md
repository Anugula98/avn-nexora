> **Archived on 2026-12-17.** Not maintained. The [archive list](README.md) names the current document.

# Wagtail storefront editing

After running Django migrations, open `/cms-admin/` with an editor account. Use an existing **Editorial home page**, or run `python manage.py seed_storefront` to create an editable starter draft under the default Wagtail site. Use `--site-id` for a specific site. Use `--publish` only for reviewed content or isolated local testing. Running the seed again leaves existing editorial work in place.

The home page controls the announcement, grouped navigation, footer and ordered body. Section settings include type, visibility, title, description, layout, colour treatment, media, CTA links and optional catalog slugs. Section types cover all twenty requested placements. Collection names such as Best Sellers reflect editorial selections. Publish only when the source selection has been verified. The newsletter placement currently links to an approved service.

Use the **Preview** action to inspect the current draft in the Wagtail admin. The preview is a native editorial preview. The storefront consumes only public live pages and caches the response for up to 30 seconds under normal revalidation. Wagtail's `publish_scheduled_pages` management command must run periodically for scheduled publication.

Create **Editorial page** entries for guides, FAQs, services, portfolio and marketing pages, then link to `/pages/<slug>`. Place blog posts below the Wagtail blog index and link to `/blog` or `/blog/<slug>`. Continue using the legal workflow for public policy review. For category visibility on a CMS link, set its category slug. The frontend hides that link when the catalog has no active non-demo products in the configured category.
