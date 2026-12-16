import Link from "next/link";
import { FallbackImage } from "@/components/media/FallbackImage";
import { buttonVariants } from "@/components/ui/button";
import { icons, type LucideIcon } from "@/components/ui/icons";
import { ProductCard } from "@/components/catalog/ProductCard";
import { CategoryTileImage } from "./CategoryTileImage";
import {
  editorialImageUrl, type Storefront, type StorefrontLink, type StorefrontImage, type StorefrontSection,
} from "@/services/storefront";

// Pictures come from Django admin (Category > Pictures). These icons show when there is none.
const categoryIcons = {
  "3d-printers": icons.printers,
  "3d-scanners": icons.scanners,
  filaments: icons.filaments,
  resins: icons.resins,
  resin: icons.resins,
  accessories: icons.accessories,
  "spare-parts": icons.spareParts,
  "3d-printing-services": icons.customPrint,
} satisfies Record<string, LucideIcon>;
type CategorySlug = keyof typeof categoryIcons;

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
  return {
    image: item.image_url && editorialImageUrl(item.image_url),
    Icon: slug && Object.hasOwn(categoryIcons, slug) ? categoryIcons[slug as CategorySlug] : icons.category,
  };
}

function imageSrcSet(image: StorefrontImage) {
  const widths = new Map(image.srcSet?.map((item) => [item.width, editorialImageUrl(item.src)]));
  return [...widths].map(([width, src]) => `${src} ${width}w`).join(", ") || undefined;
}

export function SectionImage({ section, priority = false }: { section: StorefrontSection; priority?: boolean }) {
  const image = section.image ?? section.mobileImage;
  if (!image) return null;
  const mobile = section.mobileImage;
  return (
    <picture className="store-section-image">
      {mobile && section.image && (
        <source media="(max-width: 640px)" srcSet={imageSrcSet(mobile) || editorialImageUrl(mobile.src)} sizes="100vw" />
      )}
      <FallbackImage
        src={editorialImageUrl(image.src)} srcSet={imageSrcSet(image)}
        sizes={section.layout === "split" ? "(max-width: 760px) 100vw, 55vw" : "100vw"}
        alt={image.alt} width={image.width} height={image.height}
        loading={priority ? "eager" : "lazy"} fetchPriority={priority ? "high" : undefined}
        decoding="async"
      />
    </picture>
  );
}

export function StorefrontSectionView({ section, hero = false }: { section: StorefrontSection; hero?: boolean }) {
  const Heading = hero ? "h1" : "h2";
  const useLinkGrid = section.layout === "grid" && section.kind !== "hero";
  return (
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
            <div className={`store-cta-row ${section.background === "graphite" ? "dark" : ""}`}>
              {section.links.map((item, linkIndex) => (
                <Link key={item.href} href={item.href} className={buttonVariants({ variant: linkIndex > 0 ? "outline" : "default" })}>
                  {item.label}<icons.next size={16} aria-hidden="true" />
                </Link>
              ))}
            </div>
          )}
        </div>
      ) : null}
      <SectionImage section={section} priority={hero} />
      {useLinkGrid && !!section.links?.length && (
        <ul className="store-section-links" data-kind={section.kind}>
          {section.links.map((item) => {
            const { image, Icon } = categoryTile(item);
            return (
              <li key={item.href}>
                <Link href={item.href} className="store-tile">
                  {section.kind === "categories" && image && <CategoryTileImage src={image} />}
                  <span className="store-tile-icon"><Icon size={20} aria-hidden="true" /></span>
                  <strong>{item.label}</strong>
                  {item.description && <span>{item.description}</span>}
                  <icons.next size={16} className="store-tile-arrow" aria-hidden="true" />
                </Link>
              </li>
            );
          })}
        </ul>
      )}
      {!!section.products?.length && (
        <div className="store-section-products grid grid-cols-2 gap-x-3 gap-y-8 sm:gap-x-4 lg:grid-cols-4">
          {section.products.map((product) => <ProductCard key={product.id} product={product} compact />)}
        </div>
      )}
    </section>
  );
}

/** Blog and CMS pages. The home page has its own layout: see components/home3d/Home3D. */
export function StorefrontHome({ home }: { home: Storefront }) {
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
      {home.sections.map((section, index) => (
        <StorefrontSectionView key={section.id} section={section} hero={index === heroIndex} />
      ))}
    </div>
  );
}
