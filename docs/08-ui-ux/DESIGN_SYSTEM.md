# Design system

Colours, components and 3D rules of the shop.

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

## Larger parts

| Component | Usage |
| --- | --- |
| `Header`, `Footer`, `StoreSearch` | Global navigation, editorial announcement, search and account actions |
| `MiniCart` | Cart drawer in the header: products, subtotal, links to the cart and checkout |
| `StorefrontHome` | Ordered Wagtail sections, responsive images, links and catalog collections |
| `CatalogListing`, `CatalogFilters`, `CatalogFields` | Shop, category and search pages: filters in the address, drawer on phones, sort, page numbers |
| `ProductCard`, `QuickProduct` | The one product card (homepage, shop, related products) and its preview. `compact` for narrow columns, `list` for the list view |
| `ProductInteractive`, `ProductPhotos`, `BuyBar` | Product page: pictures and 3D, variant choice, buying; the bar at the bottom of a phone |
| `MaterialView`, `mapProduct` | Spool or resin bottle in the chosen colour; the product data that cards and 3D need |
| `PrintConfigurator` | Existing upload, preview, configuration and quotation flow |
| `PaymentCheckout` | Razorpay button, test payment and payment messages, after an order is made |
| `Navigation` | The shop's links, in the bar under the header and in the mobile menu. Escape closes an open group |
| `PageHeader` | The title of a page, with one line of text and an optional action |
| `RichText` | Text from Django admin: headings, lists, quotes, tables, bold and links. HTML stays plain text |
| `useSignedIn` | Says whether the visitor is signed in, without an error for guests |
| `AuthCard`, `AccountHeader` | The box of the sign-in pages, and the top of an account page |
| `AccountCollection` | A whole page with one list of records: loading, sign-in, empty, filter buttons and live updates. Orders, quotations, invoices, returns and models use it |
| `RecordCard`, `Picture`, `RecordSummary`, `ProgressSteps`, `FilterChips`, `LiveNote` | The parts of those pages: one record, its picture or icon, the band on top of one order or quotation, its steps, filters, and the "Live" note |
| `AccountShell`, `accountPages` | The account menu at the left of every account page (wide screens); the one list of account pages |
| `OrderDetails`, `ItemPicture` | One order: progress, parcel, items, address, payment, cancel and return. The steps come from the order's own history (`src/lib/accountRecords.ts`) |
| `AddressFields` | The boxes of a delivery address, for the address book and quotations |
| `TrackingForm` | Order and shipment lookup with guest credentials or authenticated ownership; refreshes itself until the order is finished |
| `TrustStrip`, `CategoryTileImage` | Home page delivery, warranty, payment and support facts; category tile picture with an icon when the image is missing |
| `home3d/*` (`Home3D`, `PrinterHero`, `Categories`, `ModelStudio`) | The 3D home page. All 3D pictures (`components/three/Turntable`) share one WebGL renderer (`src/three/turntable.js`). Pictures, icons or a flat spool show until 3D is ready, and where it does not run |
| `ProductViewer3D`, `Viewer3DShell` | "View in 3D" for a product with its own GLB file: zoom, tilt and full screen |
| `ModelViewer3D` | Custom-print preview: printer build volume, red outline when too big, live size, overhang and wireframe modes |
| `CameraButtons` | Rotate, tilt, zoom and reset buttons, so every 3D view works without a mouse |

## 3D rules

- Load every canvas with `dynamic(..., { ssr: false })`; never import three.js from code in the main bundle.
- `canRun3D()` (`src/lib/webgl.ts`) decides whether storefront 3D runs. Reduced motion, data saver, phones with four cores
  or fewer, and missing or software-only WebGL keep the static image. The custom-print viewer needs only plain WebGL.
- Pixel ratio is capped by `maxPixelRatio()`: 1.5 on phones, 2 elsewhere. `useInView()` pauses off-screen canvases and hidden tabs.
- Read colours with `cssColor("--token")`; do not write them into scene code.
- The hero imports from the source files of three.js (`three/src`) to stay under 150 kB gzip. Keep it separate from the react-three-fiber viewers.
- STL, OBJ and 3MF files are parsed in a Web Worker (`src/lib/three/modelParser.ts`). three's own 3MF loader is the fallback.
- A product's model is set in Django admin ("3D model URL"): an HTTPS `.glb` on an allowed Cloudinary host.
  The Draco decoder is served from `public/draco/`.

## Live data

- `usePolling(refresh, enabled)` runs every 30 seconds while the tab is visible and at once when the visitor returns. Account
  pages use 10 seconds (`ACCOUNT_POLL_MS`), and only while a record can still change by itself.
- `useLiveStock(slug, variants)` keeps price and stock current. Product pages themselves are cached for up to 60 seconds, so
  anything that must be exact belongs in this hook. The cart and checkout always check stock on the server.
- **Follow-up: Server-Sent Events.** The API runs on two or three synchronous Gunicorn workers and each open stream would occupy
  one, so a few visitors could block the shop. Streams need an ASGI (or other async) service first; then only `usePolling`
  callers have to change, with polling kept as the fallback.

The visual primitives live in `frontend/src/components/ui`. Site-wide tokens and the storefront layout live in `frontend/src/app/globals.css`.
