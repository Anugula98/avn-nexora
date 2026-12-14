import Link from "next/link";
import { Fragment } from "react";
import { ArrowRight, Box, Layers3, Package, PenTool, Printer, ScanLine, Wrench, type LucideIcon } from "lucide-react";
import { ProductCard } from "@/components/catalog/ProductCard";
import { categoryImageUrl } from "@/lib/site";
import { CategoryTileImage } from "./CategoryTileImage";
import { Hero3D } from "./Hero3D";
import { TrustStrip } from "./TrustStrip";
import {
  editorialImageUrl, type Storefront, type StorefrontLink, type StorefrontImage, type StorefrontSection,
} from "@/services/storefront";

// The editor's own category image wins; these are the defaults for the known categories.
const categoryTiles = {
  "3d-printers": { image: categoryImageUrl("3d-printers"), icon: Printer },
  "3d-scanners": { image: categoryImageUrl("3d-scanners"), icon: ScanLine },
  filaments: { image: categoryImageUrl("filaments"), icon: Layers3 },
  resins: { image: categoryImageUrl("resins"), icon: Package },
  resin: { image: categoryImageUrl("resins"), icon: Package },
  accessories: { image: categoryImageUrl("accessories"), icon: Wrench },
  "spare-parts": { image: categoryImageUrl("spare-parts"), icon: Box },
  "3d-printing-services": { image: categoryImageUrl("3d-printing-services"), icon: PenTool },
} satisfies Record<string, { image: string; icon: LucideIcon }>;
type CategorySlug = keyof typeof categoryTiles;

// Editors may link a category by its page or by a product-type filter.
const productTypeCategory: Record<string, CategorySlug> = {
  printer: "3d-printers",
  scanner: "3d-scanners",
  filament: "filaments",
  resin: "resins",
  accessory: "accessories",
  spare_part: "spare-parts",
  service: "3d-printing-services",
};

function categoryTile(item: StorefrontLink) {
  const type = item.href.match(/[?&]product_type=([a-z_]+)/)?.[1];
  const slug = item.href.match(/^\/categories\/([^/?#]+)/)?.[1] ?? (type && productTypeCategory[type]);
  const known = slug && Object.hasOwn(categoryTiles, slug) ? categoryTiles[slug as CategorySlug] : null;
  return {
    image: item.image_url ? editorialImageUrl(item.image_url) : known?.image,
    Icon: known?.icon ?? PenTool,
  };
}

function imageSrcSet(image: StorefrontImage) {
  const widths = new Map(image.srcSet?.map((item) => [item.width, editorialImageUrl(item.src)]));
  return [...widths].map(([width, src]) => `${src} ${width}w`).join(", ") || undefined;
}

function SectionImage({ section, priority }: { section: StorefrontSection; priority: boolean }) {
  const image = section.image ?? section.mobileImage;
  if (!image) return null;
  const mobile = section.mobileImage;
  return (
    <picture className="store-section-image">
      {mobile && section.image && (
        <source media="(max-width: 640px)" srcSet={imageSrcSet(mobile) || editorialImageUrl(mobile.src)} sizes="100vw" />
      )}
      <img
        src={editorialImageUrl(image.src)} srcSet={imageSrcSet(image)}
        sizes={section.layout === "split" ? "(max-width: 760px) 100vw, 55vw" : "100vw"}
        alt={image.alt} width={image.width} height={image.height}
        loading={priority ? "eager" : "lazy"} fetchPriority={priority ? "high" : undefined}
        decoding="async"
      />
    </picture>
  );
}

/** `landing` adds the parts that belong to the home page only (blog and CMS pages share this component). */
export function StorefrontHome({ home, landing = false }: { home: Storefront; landing?: boolean }) {
  const heroIndex = home.sections.findIndex((section) => section.kind === "hero" && section.title);
  return (
    <div className="store-home">
      {heroIndex < 0 && (
        <header className="store-home-intro">
          <h1>{home.title}</h1>
          {home.subtitle && <p>{home.subtitle}</p>}
          {home.description && <p>{home.description}</p>}
        </header>
      )}
      {landing && heroIndex < 0 && <TrustStrip />}
      {home.sections.map((section, index) => {
        const hero = index === heroIndex;
        const Heading = hero ? "h1" : "h2";
        const useLinkGrid = section.layout === "grid" && section.kind !== "hero";
        return (
          <Fragment key={section.id}>
          <section
            className={`store-section ${hero ? "store-hero" : ""}`}
            data-layout={section.layout || "stack"}
            data-background={section.background || "surface"}
            data-image={Boolean(section.image || section.mobileImage)}
            aria-labelledby={section.title ? `section-${section.id}` : undefined}
          >
            {(section.title || section.description || section.links?.length) ? (
              <div className="store-section-copy">
                {section.eyebrow && <p className="store-eyebrow">{section.eyebrow}</p>}
                {section.title && <Heading id={`section-${section.id}`}>{section.title}</Heading>}
                {section.description && <p className="store-section-description">{section.description}</p>}
                {!useLinkGrid && !!section.links?.length && (
                  <div className="store-cta-row">
                    {section.links.map((item, linkIndex) => (
                      <Link key={item.href} href={item.href} className={`store-button ${linkIndex > 0 ? "store-button-secondary" : ""}`}>
                        {item.label}<ArrowRight size={16} aria-hidden="true" />
                      </Link>
                    ))}
                  </div>
                )}
              </div>
            ) : null}
            {landing && hero && (section.image || section.mobileImage)
              ? <Hero3D><SectionImage section={section} priority /></Hero3D>
              : <SectionImage section={section} priority={hero} />}
            {useLinkGrid && !!section.links?.length && (
              <ul className="store-section-links" data-kind={section.kind}>
                {section.links.map((item) => {
                  const { image, Icon } = categoryTile(item);
                  return (
                    <li key={item.href}>
                      <Link href={item.href} className="store-tile">
                        {section.kind === "categories" && image && <CategoryTileImage src={image} />}
                        <span className="store-tile-icon"><Icon size={22} aria-hidden="true" /></span>
                        <strong>{item.label}</strong>
                        {item.description && <span>{item.description}</span>}
                        <ArrowRight size={16} className="store-tile-arrow" aria-hidden="true" />
                      </Link>
                    </li>
                  );
                })}
              </ul>
            )}
            {!!section.products?.length && (
              <div className="store-section-products grid gap-5 sm:grid-cols-2 lg:grid-cols-4">
                {section.products.map((product) => <ProductCard key={product.id} product={product} />)}
              </div>
            )}
          </section>
          {landing && hero && <TrustStrip />}
          </Fragment>
        );
      })}
    </div>
  );
}
