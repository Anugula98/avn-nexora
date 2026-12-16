import Link from "next/link";
import { SectionImage, StorefrontSectionView } from "@/components/storefront/StorefrontHome";
import { TrustStrip } from "@/components/storefront/TrustStrip";
import type { Storefront, StorefrontLink } from "@/services/storefront";
import { Categories } from "./Categories";
import { ModelStudio } from "./ModelStudio";
import { PrinterHero } from "./PrinterHero";
import { ProductCard } from "@/components/catalog/ProductCard";
import "./home3d.css";

const standardLinks: StorefrontLink[] = [
  { label: "Explore the shop", href: "/shop" },
  { label: "Start a custom print", href: "/custom-print" },
];

/**
 * The home page. Sections keep the order set in Wagtail, except that the services section moves
 * into the model studio at the end. Kinds without a 3D version look as they do on other pages.
 */
export function Home3D({ home }: { home: Storefront }) {
  const hero = home.sections.find((section) => section.kind === "hero" && section.title);
  const services = home.sections.find((section) => section.kind === "services" && section.links?.length);
  const sections = home.sections.filter((section) => section !== hero && section !== services);
  return (
    <div className="h3d">
      <PrinterHero
        title={home.hero3d?.title || hero?.title || home.title}
        text={home.hero3d?.text || hero?.description || home.description || home.subtitle}
        part={home.hero3d?.part} colours={home.hero3d?.colours}
        links={hero?.links?.length ? hero.links : standardLinks}
        poster={hero && (hero.image || hero.mobileImage) ? <SectionImage section={hero} priority /> : undefined}
      />
      <div className="store-width h3d-trust"><TrustStrip /></div>
      {sections.map((section) => {
        const id = `section-${section.id}`;
        if (section.kind === "categories") {
          if (!section.links?.length) return null; // Staff took every category off the home page.
          return <Categories key={section.id} id={id} title={section.title || "Shop by category"} items={section.links} />;
        }
        if (section.products?.length) {
          return (
            <section key={section.id} className="store-width h3d-section" aria-labelledby={id}>
              <div className="h3d-section-head">
                <h2 id={id}>{section.title || "Featured products"}</h2>
                {section.links?.map((link) => (
                  <Link key={link.href} href={link.href} className="h3d-text-link">{link.label}</Link>
                ))}
              </div>
              <div className="h3d-products">
                {section.products.map((product) => <ProductCard key={product.id} product={product} />)}
              </div>
            </section>
          );
        }
        return (
          <div key={section.id} className="store-width h3d-section">
            <StorefrontSectionView section={section} />
          </div>
        );
      })}
      <ModelStudio servicesTitle={services?.title} services={services?.links ?? []} />
    </div>
  );
}
