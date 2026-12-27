import type { Metadata } from "next";
import Link from "next/link";
import { ContactInquiryForm } from "@/components/about/ContactInquiryForm";
import { buttonVariants } from "@/components/ui/button";
import { icons } from "@/components/ui/icons";
import { PageHeader } from "@/components/ui/page-header";
import { EmptyState } from "@/components/ui/states";
import { cn } from "@/lib/utils";
import { getAboutData, type AboutPicture } from "@/services/about";
import { editorialImageUrl } from "@/services/storefront";

export const dynamic = "force-dynamic";

/** Our own pictures, until staff choose others in Wagtail. */
const ownPictures: Record<string, string | undefined> = {
  hero: "/storefront/pages/hero0.webp",
  who: "/storefront/pages/spool-close-up.webp",
  "/shop": "/storefront/pages/family.webp",
  "/custom-print": "/storefront/pages/phone-case.webp",
  "/b2b": "/storefront/pages/corp.webp",
};

function Picture({ picture, own, alt = "", sizes, first = false, className }: {
  picture: AboutPicture | null; own?: string; alt?: string; sizes: string; first?: boolean; className?: string;
}) {
  const src = picture ? editorialImageUrl(picture.src) : own;
  if (!src) return null;
  const srcSet = picture?.srcset.split(", ").map((item) => editorialImageUrl(item)).join(", ");
  return (
    // eslint-disable-next-line @next/next/no-img-element -- already resized by Wagtail, or a small file of our own
    <img
      src={src} srcSet={srcSet || undefined} sizes={srcSet ? sizes : undefined} alt={picture ? picture.alt : alt}
      loading={first ? "eager" : "lazy"} fetchPriority={first ? "high" : undefined} className={className}
    />
  );
}

/** The city is not repeated when the address already names it. */
function placeOf(city: string, address: string): string {
  const named = city && address.toLowerCase().includes(city.split(",")[0].trim().toLowerCase());
  return [named ? "" : city, address].filter(Boolean).join("\n");
}

export async function generateMetadata(): Promise<Metadata> {
  const about = await getAboutData();
  return {
    title: about?.page?.seo_title || about?.seo_title || about?.title || "About Us | AVN Nexora",
    description: about?.page?.seo_description || about?.seo_description || about?.subtitle || undefined,
    alternates: { canonical: about?.canonical_url || "/about" },
  };
}

export default async function AboutPage() {
  const about = await getAboutData();
  if (!about?.page) {
    return (
      <div className="space-y-8 py-4">
        <PageHeader title="About AVN Nexora" />
        <EmptyState
          icon={icons.info}
          title="About information is currently unavailable"
          text="We could not load the company details from the server right now. You can still reach our support team."
        >
          <Link href="/support" className={buttonVariants({ size: "default" })}>Go to Support</Link>
        </EmptyState>
      </div>
    );
  }

  const { page, contact, stats = [] } = about;
  const details = [
    { icon: icons.corporate, name: "Company", value: contact.company_name ?? "" },
    { icon: icons.mail, name: "Email", value: contact.email, href: `mailto:${contact.email}` },
    { icon: icons.phone, name: "Phone", value: contact.phone, href: `tel:${contact.phone.replace(/[^+\d]/g, "")}` },
    { icon: icons.location, name: "Location", value: placeOf(contact.city, contact.address) },
    { icon: icons.clock, name: "Support hours", value: contact.support_hours },
    { icon: icons.invoices, name: "GSTIN", value: contact.gstin },
  ].filter((item) => item.value);

  return (
    <div className="pg pg-wide">
      {about.structured_data && (
        <script
          type="application/ld+json"
          dangerouslySetInnerHTML={{ __html: JSON.stringify(about.structured_data).replace(/</g, "\\u003c") }}
        />
      )}

      <section className="pg-hero">
        <Picture picture={page.hero_picture} own={ownPictures.hero} alt="3D printer building a blue vase from a spool of filament" sizes="100vw" first />
        <div className="store-width">
          <div>
            <h1>{page.hero_title}</h1>
            {page.hero_text && <p className="pg-lead">{page.hero_text}</p>}
            <div className="pg-actions">
              <Link href="/shop" className={buttonVariants({ size: "lg", variant: "cart" })}>Browse filaments</Link>
              <Link href="/custom-print" className={buttonVariants({ size: "lg", variant: "outline" })}>Start a custom print</Link>
            </div>
          </div>
        </div>
      </section>

      {!!stats.length && (
        <section className="pg-numbers" aria-label="Our range">
          <dl className="store-width">
            {stats.map((stat) => <div key={stat.label}><dt>{stat.label}</dt><dd>{stat.value}</dd></div>)}
          </dl>
        </section>
      )}

      <section className="store-width pg-section pg-who" aria-labelledby="who-we-are">
        <Picture picture={page.who_picture} own={ownPictures.who} alt="Close view of red filament wound on a spool" sizes="(max-width: 900px) 100vw, 620px" className="pg-picture aspect-[5/4]" />
        <div>
          <h2 id="who-we-are" className="mb-5">{page.who_title}</h2>
          {/* Clean HTML from the editor in Wagtail */}
          <div className="pg-who-text" dangerouslySetInnerHTML={{ __html: page.who_html }} />
          {!!page.points.length && (
            <ul className="mt-6 grid gap-3">
              {page.points.map((point) => (
                <li key={point} className="flex items-start gap-3"><icons.check size={20} className="mt-0.5 shrink-0 text-primary" aria-hidden="true" />{point}</li>
              ))}
            </ul>
          )}
        </div>
      </section>

      {!!page.services.length && (
        <section className="store-width pg-section" aria-labelledby="what-we-do">
          <h2 id="what-we-do" className="mb-6">What we do</h2>
          <ul className="pg-three">
            {page.services.map((service) => (
              <li key={service.title}>
                <Link href={service.href} className="pg-box pg-lift flex h-full flex-col overflow-hidden">
                  <Picture picture={service.picture} own={ownPictures[service.href]} sizes="(max-width: 900px) 100vw, 430px" className={cn("aspect-[16/10] w-full object-cover", service.href === "/b2b" ? "object-right" : "object-[78%_50%]")} />
                  <span className="flex flex-1 flex-col gap-2 p-6">
                    <strong className="font-display text-xl font-bold">{service.title}</strong>
                    <span className="flex-1 text-muted-foreground">{service.text}</span>
                    <span className="pg-link mt-2 inline-flex items-center gap-2">{service.link_label}<icons.next size={16} aria-hidden="true" /></span>
                  </span>
                </Link>
              </li>
            ))}
          </ul>
        </section>
      )}

      <section className="store-width pg-section pg-contact" aria-labelledby="talk-to-us">
        <div>
          <h2 id="talk-to-us" className="mb-3">Talk to us</h2>
          <p className="text-muted-foreground">For help with an order, use <Link className="pg-link underline" href="/support">Support</Link>. For anything else, write to us here.</p>
          {!!details.length && (
            <dl className="mt-6 grid gap-5">
              {details.map(({ icon: Icon, name, value, href }) => (
                <div key={name} className="flex items-start gap-4">
                  <Icon size={24} className="mt-0.5 shrink-0 text-primary" aria-hidden="true" />
                  <div className="min-w-0">
                    <dt className="text-sm text-muted-foreground">{name}</dt>
                    <dd className="whitespace-pre-line break-words">{href ? <a className="pg-link" href={href}>{value}</a> : value}</dd>
                  </div>
                </div>
              ))}
            </dl>
          )}
          {!!contact.social.length && (
            <ul className="mt-7 flex flex-wrap gap-3" aria-label="Social media">
              {contact.social.map((item) => (
                <li key={item.label}>
                  <a href={item.href} target="_blank" rel="noopener noreferrer" className={buttonVariants({ variant: "outline" })}>{item.label}</a>
                </li>
              ))}
            </ul>
          )}
        </div>
        <ContactInquiryForm />
      </section>
    </div>
  );
}
