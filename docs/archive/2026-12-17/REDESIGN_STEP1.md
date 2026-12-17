> **Archived on 2026-12-17.** Not maintained. The [archive list](README.md) names the current document.

# Redesign, step 1: what will change

Inspected 2026-12-16. No code has been changed. Nothing starts until the owner approves this list.

**How it was checked:** the code of the storefront pages and components in use was read, and 30 addresses on the staging site were opened signed out at 360, 768 and 1440 px in the dark theme (4 of them also in light at 1440 px). Signed-in pages, a filled cart and the payment step were checked in code only. The 7 staff pages were only skimmed.

**Design source:** the folder `avn-nexora-3d` is not in the project. The homepage already built from it (`src/three`, `src/components/home3d`) is the reference.

## 1. Problems found

### Broken or wrong

| # | Where | Problem | Fix |
|---|---|---|---|
| 1 | Footer | Shipping, Returns, Privacy and Terms all open "Page not found" on staging. The pages are not published (launch item L-73) | Content is needed from the owner. The footer will hide a policy link until its page is published |
| 2 | Wishlist, orders, account (signed out) | Customers see "Authentication credentials were not provided." | Show "Sign in to see your wishlist" with a Sign in button |
| 3 | Wishlist (signed out) | Shows the error and "No saved wishlist items" together | Show the sign-in message only |
| 4 | Wishlist | If Remove fails, nothing is shown | Show an error message |
| 5 | Shop, list view | Description, colours and price fall below the picture and the right side stays empty. On a phone it looks almost the same as the grid view | New list card: picture left, details middle, price and buttons right |
| 6 | Product, cart, checkout, orders, invoices, quotes, menu cart | Prices such as ₹2811.00 and "INR 1299.00" | ₹2,811 everywhere, through one price component |
| 7 | Compare | The first screen is only a list of names. "Compare" on a product replaces the earlier choice | Product cards to choose from. Choices add up to 4 and stay in the address |
| 8 | Cart | No pictures. Typing a quantity sends a request for each key pressed | Picture, − / + stepper, and one request when the value is final |
| 9 | Business and Support | 13 form fields have no label, only grey hint text. White or very faint borders differ from all other pages | Shared labelled fields and cards |
| 10 | Quote address form | Fields have hint text but no visible labels | Shared labelled fields |
| 11 | Business, Support | Success and error messages are not announced to screen readers | Shared alert component |
| 12 | Business, phone | City, State and PIN squeezed into three small boxes; "PIN Cod" is cut off | One column on phones |
| 13 | Product page | Uneven empty space above the breadcrumb | Same page spacing everywhere |
| 14 | Order, quote, return and invoice status | Raw codes such as `pending_payment` | Readable status badges |
| 15 | Checkout payment | Closing the Razorpay window shows no message at all | Show "Payment not completed. You can try again." Appearance only |

No page scrolls sideways at any of the three widths.

### Missing states

| State | Missing on |
|---|---|
| Loading skeleton | All pages except shop, category and product. Others show plain "Loading…" text or nothing |
| Empty state with a next step | Orders, quotes, personalised orders, support tickets, menu cart, blog |
| Error with "Try again" | All pages except product |
| Error page (500) | Whole site: there is no general error page |
| "No results" and loading | Search suggestions |
| Confirmation before acting | Cancel order, remove address |

### Size and style, measured

| Rule | Today |
|---|---|
| Touch area 44 px | Most buttons and fields are 32 to 42 px high. Shop: 12 of 14 controls too small on a phone. Checkout: 10 of 10 |
| No text under 14 px | Shop: 98 text items too small. Product page: 44 |
| One radius | Five different corner sizes in use |
| Colours from tokens only | About 55 files contain fixed colours |

## 2. Shared components

Existing files stay where they are. New ones go in `components/ui`.

| Component | Today | Change |
|---|---|---|
| Button | 40 px; small size 32 px; a second style (`store-button`) and a third on the homepage | One button, 44 px, with loading and disabled states |
| Input, Label, Card | Exist, but 8 pages style their own fields | 44 px, 8 px radius, error text; used everywhere |
| Select, Textarea, Checkbox | Styled separately on each page | New |
| State list | Shared already | Uses the new Select |
| Quantity stepper | Plain number box | New: − value + |
| Colour swatch | Two versions: shop and homepage | One, based on the homepage, with "+N" |
| Badge, Price | Repeated by hand | New |
| Product card | Two versions | One, based on the homepage card |
| Breadcrumb | Two different versions | One |
| Tabs, Accordion | None | New; product details on phones, help articles |
| Modal, Drawer | Three separate dialogs | One each |
| Toast | None | New; "Added to cart" and similar |
| Alert | Same red box copied into 23 files | New |
| Pagination | Previous / Next only | Page numbers |
| Table | Two styles | One; scrolls inside its own box on phones |
| Skeleton, Empty, Error, Sign-in needed | Plain text | New |
| Viewer frame, camera buttons | Fixed colours, small buttons | New tokens, 44 px |

**Colours:** the tokens in the brief, plus success, warning and danger colours, which the brief does not give. One difference: the light accent `#087a99` is slightly too pale for small text on the page background (contrast 4.42; 4.5 is needed). Buttons keep `#087a99`; small links use `#076f8c` (5.13).

## 3. Pages

### Group 2: product pages

| Page | Change |
|---|---|
| Shop, category, search | Shorter heading. Sort moves beside the result count and applies at once. "Clear all" and readable filter names. Filter drawer on phones. Page numbers. 4, 3, 2 and 2 columns |
| Product card | Photo or 3D view, colours with "+N", price, MRP, discount, stock, wishlist, quick view, compare; equal heights |
| Product detail | Gallery with zoom and "View in 3D". Colour changes the photo, 3D, SKU, price and stock. Stepper, main buttons, warranty, specifications, related products. Price and Add to cart fixed at the bottom on phones |
| Quick view | Same parts, smaller |
| Compatibility tables, "bought together" | New table, badges and cards |

Not shown, because the project has no data for them: **reviews and ratings** and **"notify me when in stock"**. Delivery information will say only what the shop already knows: cost and days are worked out at checkout.

### Group 3: cart and checkout

| Page | Change |
|---|---|
| Menu cart | Pictures, readable prices, empty and error states |
| Cart | Pictures, stepper, summary box that stays in view |
| Checkout | Clear steps, summary first on phones behind one tap, new fields. Appearance only |
| Order received, payment failed | Both stay inside checkout, as now, with a clear result screen for each. No new addresses, so the payment code is not touched |

### Group 4: account

| Page | Change |
|---|---|
| Login, register, forgot and reset password, verify email | New card and fields, show-password button. The codes that arrive by link stay filled in |
| Account | Menu tiles with icons; profile, addresses and two-step sign-in in clear sections |
| Orders, tracking, returns, invoices, uploaded models | Status badges, timeline for tracking, cards on phones |
| Wishlist | Product cards with pictures where the API gives them |
| Quotes, quote detail | Status badges, labelled address form, history timeline |

### Group 5: remaining pages

| Page | Change |
|---|---|
| Header, menus, mobile menu | Mobile menu becomes a side drawer. Menus also work fully by keyboard |
| Search suggestions | Pictures, price, arrow keys, "No results" |
| Footer | Tokens, 44 px links, hides unpublished policy links |
| Homepage | Same look. Takes the new tokens and shared card only |
| Compare | See problem 7 |
| Custom print | New fields and steps. STL preview uses the shared 3D renderer; 3MF and OBJ keep working |
| Personalised, business, support | New fields, labels, states. Help articles open as an accordion (this is the FAQ) |
| Wagtail pages, blog, policy pages | Readable text width, headings and tables styled |
| 404 | New design |
| 500 | New: `error.tsx` and `global-error.tsx` |
| `/admin/*` (7 staff pages) | **Not redesigned**: they inherit the new colours only, because staff work is done in Django admin |

### Unused files

46 components are used by no page (all of `inventory`, `pricing` and `tax`, most of `media`). They will be left as they are and not redesigned.

## 4. Icons

Only lucide-react is installed, so there is no other set to remove. Sizes in use today: 13, 14, 16, 18, 19, 20, 22, 23, 34, 40, 42 and 56. They become 16, 20 or 24. One list, `components/ui/icons.ts`, will hold each meaning once.

| Meaning | Today | New |
|---|---|---|
| 3D printers | Printer | Printer |
| 3D scanners | ScanLine | ScanLine |
| Filaments | Layers3 (**repeated**: also the logo) | Spool |
| Resins | Package (**wrong**) | FlaskConical |
| Accessories | Wrench | Wrench |
| Spare parts | Box (**repeated**: also the STL section) | Cog |
| Custom printing | PenTool | Upload |
| Personalised | None | PenTool |
| Corporate orders | None | Building2 |
| Compare, Quick view | Text only | GitCompare, Eye |
| Wishlist, Cart | Heart, ShoppingCart | Same |
| Orders | None | Package, only for orders |
| Quotations | None | FileText |
| Delivery, Warranty | Truck, ShieldCheck | Same |
| Support | Headset | Headphones |
| Secure payment | LockKeyhole | Same |
| Product without a picture | Package (**repeated**) | ImageOff |
| STL model | Box | Box, only here |
| Unknown category | Shapes; PenTool on content pages (**wrong**) | Shapes in both |
| Logo mark | Layers3 | Layers3, only here |
| 3D view | Rotate3d | Same |
| Possibly compatible, not verified | Sparkles (**unclear**) | CircleDashed |
| Announcement arrow | The text character ↗ | ArrowRight |
| Menu, close, search, theme, filters, grid, list, zoom, full screen, arrows, play, pause, warning, done, account | Correct | Same icons, standard sizes |

`Spool` does not exist in the installed version (0.475.0). It exists in 0.577.0, the last 0.x version. The plan is to upgrade to 0.577.0 rather than use a substitute.

## 5. Order of work

Branch `redesign`, from the current `main`. After each group: build, tests, list of changed files, then wait for approval.

1. Shared components, tokens and icons
2. Product pages
3. Cart and checkout
4. Account
5. Remaining pages, then the final check on phone and desktop

Razorpay, order, tax, price and stock logic, API calls, addresses and Wagtail fields stay as they are.
