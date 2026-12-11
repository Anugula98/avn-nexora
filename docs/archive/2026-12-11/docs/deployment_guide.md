# Storefront deployment

1. Use the existing Render topology and environment documented in [Render deployment](RENDER_DEPLOYMENT.md). Set `INTERNAL_API_URL` to the backend URL including `/api/v1`. Use `NEXT_PUBLIC_API_URL=/api/v1` when the shop and backend use different sites. The frontend build adds a same-origin rewrite and browser cookies stay on the storefront origin. Add the storefront origin to Django's trusted CSRF origins. Set `NEXT_PUBLIC_SITE_URL` to the canonical storefront origin.
2. Run Django migrations for the editorial fields. In a fresh editorial installation, create a starter draft with `python manage.py seed_storefront`, review it in Wagtail, then publish it.
3. Build the Next.js standalone app and serve the public assets. Confirm that `/api/v2/cms/storefront/` resolves the correct Wagtail site and that both Wagtail media and catalog media are reachable from the browser.
4. Run the staging checkout and customer model workflow with sandbox credentials. Validate webhook acknowledgements, payment capture, Cloudinary upload and expiry, and Wagtail scheduling.

For rollback, redeploy the prior paired backend and frontend builds. The editorial migration adds fields to the existing Wagtail home page. Keep the additive migration in place when rolling back binaries. Use a Wagtail revision for content rollback. Preserve payment and order records for reconciliation across a build rollback.
