import Link from "next/link";
import { ArrowRight, Box, Layers3, Package, PenTool, Printer, Wrench } from "lucide-react";
import { ProductCard } from "@/components/catalog/ProductCard";
import {
  editorialImageUrl, type Storefront, type StorefrontImage, type StorefrontSection,
} from "@/services/storefront";

const categoryIcons = {
  printer: Printer,
  filament: Layers3,
  resin: Package,
  accessory: Wrench,
  spare_part: Box,
};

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
      {home.sections.map((section, index) => {
        const hero = index === heroIndex;
        const Heading = hero ? "h1" : "h2";
        const useLinkGrid = section.layout === "grid" && section.kind !== "hero";
        return (
          <section
            key={section.id}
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
            <SectionImage section={section} priority={hero} />
            {useLinkGrid && !!section.links?.length && (
              <ul className="store-section-links" data-kind={section.kind}>
                {section.links.map((item) => {
                  const type = item.href.match(/[?&]product_type=([a-z_]+)/)?.[1] as keyof typeof categoryIcons;
                  const Icon = categoryIcons[type] || PenTool;
                  return (
                    <li key={item.href}>
                      <Link href={item.href} className="store-tile">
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
        );
      })}
    </div>
  );
}
