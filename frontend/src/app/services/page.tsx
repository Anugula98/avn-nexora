import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { ServiceEnquiryForm } from "@/components/services/ServiceEnquiryForm";
import { ServiceGallery } from "@/components/services/ServiceGallery";
import { buttonVariants } from "@/components/ui/button";
import { icons } from "@/components/ui/icons";
import { PagePicture } from "@/components/ui/page-picture";
import { WhatsAppIcon } from "@/components/ui/social-icons";
import { getCompany, getServices } from "@/services/storefront";

/** Not made during the build: the API is away then, and the first visitor after a deploy got "Page not found". */
export const dynamic = "force-dynamic";

/** Our own illustrations, until staff add photos in Wagtail. */
const illustrations: Record<string, { src: string; alt: string } | undefined> = {
  "rapid-prototyping": { src: "/storefront/pages/phone-case.webp", alt: "Red phone case with a honeycomb back" },
  "fdm-3d-printing": { src: "/storefront/print-head.webp", alt: "Print head building a blue impeller" },
  "small-batches": { src: "/storefront/pages/corp.webp", alt: "Rows of printed gears in white, blue and orange" },
  "models-and-miniatures": { src: "/storefront/pages/family.webp", alt: "Printed vase and gear in front of filament spools" },
};

const anchor = (title: string) => title.toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "");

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
      <section className="pg-services-top">
        <PagePicture picture={page.heroPicture} sizes="100vw" first />
        <div className="store-width">
          <div className="grid justify-items-start gap-5">
            <h1>{page.heroTitle}</h1>
            {page.heroText && <p className="pg-lead">{page.heroText}</p>}
            {!!page.services.length && (
              <nav aria-label="Services on this page">
                <ul className="flex flex-wrap gap-2">
                  {page.services.map(({ title }) => <li key={title}><a href={`#${anchor(title)}`} className="pg-tag">{title}</a></li>)}
                </ul>
              </nav>
            )}
            <div className="pg-actions">
              <Link href="/custom-print" className={buttonVariants({ size: "lg", variant: "cart" })}>Upload a model</Link>
              {chat && (
                <a href={chat.href} target="_blank" rel="noopener noreferrer" className={buttonVariants({ size: "lg", variant: "outline" })}>
                  <WhatsAppIcon size={20} aria-hidden="true" />Ask on WhatsApp
                </a>
              )}
            </div>
          </div>
          <ServiceEnquiryForm services={page.services.map(({ title }) => title)} />
        </div>
      </section>

      {page.services.map((service) => {
        const id = anchor(service.title);
        const photos = service.pictures ?? [];
        const own = illustrations[id];
        const picture = !photos.length && (service.picture || own);
        return (
          <section key={service.title} id={id} aria-labelledby={`${id}-title`} className="pg-service">
            <div className="store-width">
              <div className={picture ? "pg-service-row" : undefined}>
                <div className="grid justify-items-start gap-4">
                  <h2 id={`${id}-title`}>{service.title}</h2>
                  {service.text.split(/\n\s*\n/).map((paragraph) => <p key={paragraph} className="pg-mute max-w-3xl text-lg">{paragraph}</p>)}
                  {!!service.materials?.length && (
                    <ul className="flex flex-wrap gap-2">{service.materials.map((name) => <li key={name} className="pg-tag">{name}</li>)}</ul>
                  )}
                  <Link href={service.href} aria-label={`${service.link_label}: ${service.title}`} className={buttonVariants({ size: "lg", variant: "outline", className: "mt-2" })}>
                    {service.link_label}<icons.next size={20} aria-hidden="true" />
                  </Link>
                </div>
                {picture && <PagePicture picture={service.picture} own={own?.src} alt={own?.alt} sizes="(max-width: 900px) 100vw, 640px" className="pg-picture" />}
              </div>
              {!!photos.length && <ServiceGallery service={service.title} pictures={photos} />}
            </div>
          </section>
        );
      })}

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
