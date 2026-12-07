# Storefront design system

AVN Nexora uses the tagline **PRINT • INNOVATE • EXPLORE**. The palette is based on teal `#007D91`, cyan `#06B6D4`, graphite `#101820`, platinum `#E2E8F0`, white and gold `#D4AF37`. The dark palette uses a lighter teal accent for readable foreground controls.

The semantic tokens are in `frontend/src/app/globals.css` and map into the existing Tailwind theme. Use Inter for body text and Space Grotesk for headings. Latin variable fonts are self-hosted with bundled OFL licenses.

The shared page gutter scales with viewport width. Use the existing button, input and label primitives for transaction forms. Use the shared storefront CTA and surface classes for editorial and catalog content. Prefer semantic controls and native dialog behavior for focus, Escape and modal isolation. Pair stock and error styling with text. Use real catalog media and label assets with useful alternative text.
