> **Archived on 2026-12-17.** Not maintained. The [archive list](README.md) names the current document.

# Storefront design system

AVN Nexora uses the tagline **PRINT • INNOVATE • EXPLORE**. The look comes from the 3D home page.

## Tokens

All colours, corner sizes and fonts are in `frontend/src/app/globals.css`, for the dark and the light theme. `frontend/tailwind.config.ts` gives them Tailwind names. Pages use these names, never a fixed colour.

| Tailwind name | Use |
| --- | --- |
| `bg-background`, `bg-surface`, `bg-muted` | Page, panel, raised |
| `text-foreground`, `text-muted-foreground` | Text, soft text |
| `bg-primary`, `text-primary` | Accent. `text-primary` is a little darker in the light theme, so small links stay readable |
| `border-border`, `border-input` | Lines; the edge of fields and outlined buttons |
| `success`, `warning`, `danger` | Messages and statuses, also as `bg-success/10` |
| `rounded-md`, `rounded-lg`, `rounded-xl` | 8px buttons and fields, 12px cards, 14px pictures |

Space Grotesk is for headings and Inter for text, both self-hosted. Body text is 16px. `text-xs` is 14px, because no text may be smaller.

## Components

They are in `frontend/src/components/ui`. Use one before writing new markup.

| For | Files |
| --- | --- |
| Forms | `button`, `input`, `select`, `textarea`, `checkbox`, `field` (label, help and error), `quantity-stepper` |
| Products | `price`, `badge` (also `StatusBadge`), `swatches` |
| Layout | `card`, `table`, `tabs`, `accordion`, `breadcrumb`, `pagination` |
| Messages | `alert` (stays on the page), `toast` (short confirmation), `dialog` (`Modal`, `Drawer`) |
| States | `skeleton` (loading), `states` (empty, error, sign in needed) |

Buttons and fields are at least 44px high. An icon without text needs an `aria-label`.

## Icons

`components/ui/icons.ts` is the only file that imports lucide-react. It lists each icon by meaning, once. Sizes are 16, 20 and 24. A test checks this.
