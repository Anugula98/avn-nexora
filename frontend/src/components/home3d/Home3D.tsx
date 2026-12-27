import { SectionImage, StorefrontSectionView } from "@/components/storefront/StorefrontHome";
import { BrandTiles } from "@/components/storefront/BrandTiles";
import { TrustStrip } from "@/components/storefront/TrustStrip";
import { PromoRail } from "@/components/banners/PromoRail";
import type { Banners } from "@/services/banners";
import type { Storefront, StorefrontLink } from "@/services/storefront";
import { Categories } from "./Categories";
import { FeaturedProducts } from "./FeaturedProducts";
import { FilamentStrip } from "./FilamentStrip";
import { HomeBanners } from "./HomeBanners";
import { ModelStudio } from "./ModelStudio";
import { PrinterHero } from "./PrinterHero";
import "./home3d.css";

const standardLinks: StorefrontLink[] = [
  { label: "Explore the shop", href: "/shop" },
  { label: "Start a custom print", href: "/custom-print" },
];

/**
 * The home page. Sections keep the order set in Wagtail, except that the services section moves
 * into the model studio, and gives way to the small banners once one is live. Kinds without a
 * version for this page look as they do on other pages. Without a large banner the hero shows.
 */
export function Home3D({ home, banners }: { home: Storefront; banners: Banners }) {
  const hero = home.sections.find((section) => section.kind === "hero" && section.title);
  const services = home.sections.find((section) => section.kind === "services" && section.links?.length);
  const sections = home.sections.filter((section) => section !== hero && section !== services);
  const poster = hero && (hero.image || hero.mobileImage) ? <SectionImage section={hero} priority /> : undefined;
  return (
    <div className="h3d">
      {banners.hero.length > 0 ? (
        <>
          <h1 className="sr-only">AVN Nexora 3D printing store</h1>
          <HomeBanners banners={banners.hero} part={home.hero3d?.part} colours={home.hero3d?.colours} poster={poster} />
        </>
      ) : (
        <PrinterHero
          title={home.hero3d?.title || hero?.title || home.title}
          text={home.hero3d?.text || hero?.description || home.description || home.subtitle}
          part={home.hero3d?.part} colours={home.hero3d?.colours}
          links={hero?.links?.length ? hero.links : standardLinks}
          poster={poster}
        />
      )}
      {!!home.filaments?.length && <FilamentStrip items={home.filaments} />}
      {sections.map((section) => {
        const id = `section-${section.id}`;
        if (section.kind === "categories") {
          if (!section.links?.length) return null; // Staff took every category off the home page.
          return <Categories key={section.id} id={id} title={section.title || "Shop by category"} items={section.links} />;
        }
        if (section.products?.length) {
          return (
            <FeaturedProducts
              key={section.id} id={id} title={section.title || "Featured products"}
              products={section.products} links={section.links ?? []}
            />
          );
        }
        return (
          <div key={section.id} className="store-width h3d-section">
            <StorefrontSectionView section={section} />
          </div>
        );
      })}
      {(home.brands?.length ?? 0) > 1 && (
        <section className="store-width h3d-section" aria-labelledby="top-brands">
          <h2 id="top-brands" className="mb-6">Top brands</h2>
          <BrandTiles brands={home.brands!} />
        </section>
      )}
      {banners.promo.length > 0 && <PromoRail banners={banners.promo} />}
      <ModelStudio servicesTitle={services?.title} services={banners.promo.length > 0 ? [] : services?.links ?? []} />
      <div className="store-width h3d-trust"><TrustStrip /></div>
    </div>
  );
}
