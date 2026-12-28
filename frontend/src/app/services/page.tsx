import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { buttonVariants } from "@/components/ui/button";
import { icons } from "@/components/ui/icons";
import { PagePicture, ownPictures } from "@/components/ui/page-picture";
import { WhatsAppIcon } from "@/components/ui/social-icons";
import { getCompany, getServices } from "@/services/storefront";

/** Not made during the build: the API is away then, and the first visitor after a deploy got "Page not found". */
export const dynamic = "force-dynamic";

/** An icon for a service without a picture, by the page it leads to. */
const serviceIcons = { "/custom-print": icons.customPrint, "/b2b": icons.corporate, "/shop": icons.filaments, "/support": icons.support };

export async function generateMetadata(): Promise<Metadata> {
  const page = await getServices();
  return {
    title: page?.seoTitle || "3D Printing Services | AVN Nexora",
    description: page?.seoDescription || page?.heroText || undefined,
    alternates: { canonical: "/services" },
  };
}

export default async function ServicesPage() {
  const [page, company] = await Promise.all([getServices(), getCompany()]);
  if (!page) notFound();
  const chat = company?.whatsapp;
  return (
    <div className="pg pg-wide">
      <section className="pg-hero">
        <PagePicture picture={page.heroPicture} own={ownPictures.hero} alt="3D printer building a blue vase from a spool of filament" sizes="100vw" first />
        <div className="store-width">
          <div>
            <h1>{page.heroTitle}</h1>
            {page.heroText && <p className="pg-lead">{page.heroText}</p>}
            <div className="pg-actions">
              <Link href="/custom-print" className={buttonVariants({ size: "lg", variant: "cart" })}>Upload a model</Link>
              {chat && (
                <a href={chat.href} target="_blank" rel="noopener noreferrer" className={buttonVariants({ size: "lg", variant: "outline" })}>
                  <WhatsAppIcon size={20} aria-hidden="true" />Ask on WhatsApp
                </a>
              )}
            </div>
          </div>
        </div>
      </section>

      {!!page.services.length && (
        <section className="store-width pg-section" aria-labelledby="our-services">
          <h2 id="our-services" className="mb-6">What we can do for you</h2>
          <ul className="pg-two">
            {page.services.map((service) => {
              const Icon = serviceIcons[service.href as keyof typeof serviceIcons] ?? icons.model;
              return (
                <li key={service.title}>
                  <Link href={service.href} className="pg-box pg-lift flex h-full flex-col overflow-hidden">
                    {service.picture && <PagePicture picture={service.picture} sizes="(max-width: 900px) 100vw, 640px" className="aspect-[16/9] w-full object-cover" />}
                    <span className="flex flex-1 flex-col gap-2 p-6">
                      {!service.picture && <Icon size={24} className="mb-2 text-primary" aria-hidden="true" />}
                      <strong className="font-display text-xl font-bold">{service.title}</strong>
                      <span className="flex-1 text-muted-foreground">{service.text}</span>
                      <span className="pg-link mt-2 inline-flex items-center gap-2">{service.link_label}<icons.next size={16} aria-hidden="true" /></span>
                    </span>
                  </Link>
                </li>
              );
            })}
          </ul>
        </section>
      )}

      {!!page.steps.length && (
        <section className="store-width pg-section" aria-labelledby="how-it-works">
          <h2 id="how-it-works" className="mb-6">How it works</h2>
          <ol className="pg-numbered pg-steps-row">
            {page.steps.map((step) => (
              <li key={step.title}><strong className="font-semibold">{step.title}</strong><span className="text-muted-foreground">{step.text}</span></li>
            ))}
          </ol>
        </section>
      )}
    </div>
  );
}
