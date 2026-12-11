# Storefront testing

Local testing uses the repository's Vitest, Playwright and pytest suites. The browser runs use an isolated SQLite database and the existing demo data command. Use production catalog content only on a reviewed staging or production database.

| Command | Scope |
| --- | --- |
| `npm run lint`, `npm run typecheck`, `npm test`, `npm run build` | Frontend static checks, components and production compilation |
| `python -m pytest -c pyproject.toml` | Backend unit and integration suites |
| `npx playwright test e2e/storefront.spec.ts e2e/shop.spec.ts e2e/checkout.spec.ts` | Responsive navigation, search, catalog, cart and guest checkout |

Initial full backend test collection was blocked by pre-existing workspace tests with unresolved imports. A run scoped to the tracked tests and new regressions records the application baseline independently.

The Playwright storefront checks can capture desktop, tablet and mobile PNGs with `STOREFRONT_SCREENSHOT_DIR` set. Provider-backed capture, live Cloudinary and Render staging require their configured environments.
