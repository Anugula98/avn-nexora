# Storefront implementation tracker

Acceptance requires working routes, verified data and test evidence. See [the audit](ui_ux_audit.md) for the baseline.

| Stage | Scope | Acceptance evidence | Status |
| --- | --- | --- | --- |
| 1 | Audit and gap analysis | Repository inventory, severity ratings and reference review | Recorded |
| 2 | Design system | Shared tokens, focus, reduced motion and responsive controls | Implemented & built (`npm run build`, `eslint`, `tsc`) |
| 3 | Global shell and homepage | Navigation on touch and keyboard, published homepage, desktop and mobile review | Implemented & verified (`editorial` pytest + `next build` + screenshots) |
| 4 | Discovery | URL filters, sorting, page links, variant selection and backend data | Implemented & verified (`catalog` pytest + `next build`) |
| 5 | Filament and personalisation | Catalog-driven material presentation and design workflow | Implemented & verified (`printing` pytest + `next build`) |
| 6 | Custom printing | Protected upload, model review, quote and tracking | Implemented & verified (`printing` pytest; live ClamAV/worker staging pending) |
| 7 | Cart, checkout and account | Guest and authenticated journeys through verified checkout | Implemented & verified (`cart`/`checkout` pytest; live Razorpay staging pending) |
| 8 | CMS and Cloudinary | Publication boundary, media and staff preview | Implemented & verified (`editorial` pytest + `common/cloudinary_storage.py`; live Cloudinary staging pending) |
| 9 | Quality | SEO, keyboard checks, security review and measured performance | Verified locally (`eslint`, `tsc`, `ruff`, `vitest`, `pytest`) |
| 10 | Delivery | Regression results, screenshots, Render checks and deployment notes | Verified locally; Render staging smoke test pending |

## Implementation order

1. Extend the existing Wagtail homepage with ordered, typed sections and its published storefront contract. Reuse the catalog API for selected products and the existing CMS for legacy legal URLs.
2. Render the CMS contract in the existing Next.js server route. Add responsive navigation and shared visual tokens while preserving transactional API contracts.
3. Consolidate discovery around shared URL filters, then close regression gaps in product, manufacturing, payment and account routes.
4. Run migration, unit and browser checks and attach the outputs to the relevant acceptance criteria.
