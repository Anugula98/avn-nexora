# UI and UX overview

The product has three places to work, each for other people.

| Place | Address | For | Built with |
| --- | --- | --- | --- |
| Shop | `/` | Customers and companies | Next.js, own [design system](DESIGN_SYSTEM.md) |
| Django admin | `/admin/` on the API address | Staff | Django admin with the Unfold theme |
| Wagtail | `/cms-admin/` on the API address | Content editors | Wagtail |

The shop also has seven simple staff pages under `/admin/…`. The owner decided on 2026-12-12 that new staff work goes into Django admin, so these pages stay as they are.

## Principles in the shop

- **Phone first.** The layout works from 360 pixels. The buy bar stays at the bottom of a phone.
- **Show facts.** Price, stock and delivery come from the server. A "Live" note says when a page refreshes itself.
- **3D is an extra.** A picture shows first and stays when the device is weak, saves data or asks for less motion.
- **Plain words for problems.** A message says what happened and what to do next. The button keeps the entered text.
- **Readable.** No text under 14 pixels, buttons at least 44 pixels high, visible focus, labels for icons.
- **Light and dark.** Both themes use the same named colours.

## States of a page

Every list and form has a loading, an empty, an error and, where needed, a sign-in state. The parts are in `frontend/src/components/ui/states.tsx` and `skeleton.tsx`.

## Accessibility

Automatic checks (axe) run in the browser tests, and Lighthouse accessibility scored 100 on 2026-12-14. A person has not yet used the shop with only a keyboard or a screen reader ([PROD-014](../PRODUCTION_LAUNCH_BLOCKERS.md#prod-014)).

## More

[Screens](SCREEN_CATALOG.md) · [Navigation](NAVIGATION_STRUCTURE.md) · [Screens per role](ROLE_BASED_SCREENS.md) · [Design system](DESIGN_SYSTEM.md)
