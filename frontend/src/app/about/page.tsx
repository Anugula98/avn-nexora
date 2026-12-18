import type { Metadata } from "next";
import Link from "next/link";
import { ContactInquiryForm } from "@/components/about/ContactInquiryForm";
import { Badge } from "@/components/ui/badge";
import { buttonVariants } from "@/components/ui/button";
import { Card, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { icons } from "@/components/ui/icons";
import { PageHeader } from "@/components/ui/page-header";
import { RichText } from "@/components/ui/rich-text";
import { EmptyState } from "@/components/ui/states";
import { getAboutData } from "@/services/about";

export const dynamic = "force-dynamic";

function resolveIcon(name: string | undefined, fallback: keyof typeof icons) {
  if (name && name in icons) {
    return icons[name as keyof typeof icons];
  }
  return icons[fallback];
}

export async function generateMetadata(): Promise<Metadata> {
  const about = await getAboutData();
  if (!about) {
    return {
      title: "About Us | AVN Nexora",
      alternates: { canonical: "/about" },
    };
  }
  return {
    title: about.seo_title || about.title,
    description: about.seo_description || about.subtitle || undefined,
    alternates: { canonical: about.canonical_url || "/about" },
  };
}

export default async function AboutPage() {
  const about = await getAboutData();
  if (!about) {
    return (
      <div className="space-y-8 py-4">
        <PageHeader title="About AVN Nexora" />
        <EmptyState
          icon={icons.info}
          title="About information is currently unavailable"
          text="We could not load the company details from the server right now. You can still reach our support team."
        >
          <Link href="/support" className={buttonVariants({ size: "default" })}>
            Go to Support
          </Link>
        </EmptyState>
      </div>
    );
  }

  const { contact, capabilities, highlights, stats = [] } = about;
  const hasContactDetails = Boolean(
    contact.email ||
    contact.phone ||
    contact.city ||
    contact.address ||
    contact.support_hours ||
    contact.gstin ||
    contact.social.length,
  );

  return (
    <div className="space-y-12 py-4">
      {about.structured_data && (
        <script
          type="application/ld+json"
          dangerouslySetInnerHTML={{
            __html: JSON.stringify(about.structured_data).replace(/</g, "\\u003c"),
          }}
        />
      )}

      <section className="space-y-4">
        {about.tagline && (
          <Badge tone="neutral" className="tracking-widest">
            {about.tagline}
          </Badge>
        )}
        <PageHeader
          title={about.title}
          text={about.subtitle || undefined}
          action={
            <div className="flex flex-wrap gap-3">
              <Link href="/shop" className={buttonVariants({ size: "default" })}>
                Browse Shop
              </Link>
              <Link href="/custom-print" className={buttonVariants({ variant: "outline", size: "default" })}>
                Custom 3D Printing
              </Link>
            </div>
          }
        />
        {!!stats.length && (
          <dl className="grid gap-4 pt-2 sm:grid-cols-2 lg:grid-cols-4">
            {stats.map((stat) => (
              <Card key={stat.label} className="p-4">
                <dt className="text-xs font-semibold uppercase tracking-wider text-muted-foreground">
                  {stat.label}
                </dt>
                <dd className="mt-1 text-2xl font-bold tracking-tight text-foreground">
                  {stat.value}
                </dd>
              </Card>
            ))}
          </dl>
        )}
      </section>

      {(about.story || !!highlights.length) && (
        <section aria-labelledby="about-story" className="grid gap-8 lg:grid-cols-5">
          {about.story && (
            <Card className={highlights.length ? "lg:col-span-3" : "lg:col-span-5"}>
              <CardHeader>
                <CardTitle id="about-story">Who we are</CardTitle>
              </CardHeader>
              <RichText text={about.story} title={about.title} />
            </Card>
          )}

          {!!highlights.length && (
            <Card className={about.story ? "flex flex-col justify-between lg:col-span-2" : "lg:col-span-5"}>
              <div>
                <CardHeader>
                  <CardTitle>Why AVN Nexora</CardTitle>
                </CardHeader>
                <ul className="space-y-4">
                  {highlights.map((item) => {
                    const Icon = resolveIcon(item.icon, "info");
                    return (
                      <li key={item.title} className="flex items-start gap-3">
                        <span className="mt-0.5 rounded-md border border-border bg-background p-2 text-primary">
                          <Icon size={18} aria-hidden="true" />
                        </span>
                        <div>
                          <p className="font-semibold text-foreground">{item.title}</p>
                          <p className="text-sm text-muted-foreground">{item.description}</p>
                        </div>
                      </li>
                    );
                  })}
                </ul>
              </div>
              <div className="mt-6 border-t border-border pt-4 text-sm text-muted-foreground">
                Need help with an existing order or serial warranty?{" "}
                <Link href="/support" className="font-semibold text-primary hover:underline">
                  Visit the Support Center
                </Link>
                .
              </div>
            </Card>
          )}
        </section>
      )}

      {!!capabilities.length && (
        <section aria-labelledby="about-capabilities" className="space-y-4">
          <h2 id="about-capabilities" className="text-2xl font-bold tracking-tight">
            What we do
          </h2>
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            {capabilities.map((cap) => {
              const Icon = resolveIcon(cap.icon, "category");
              return (
                <Card key={cap.title} className="flex flex-col justify-between">
                  <div>
                    <div className="mb-3 inline-flex rounded-md border border-border bg-background p-2.5 text-primary">
                      <Icon size={20} aria-hidden="true" />
                    </div>
                    <h3 className="text-lg font-bold tracking-tight">{cap.title}</h3>
                    <p className="mt-1.5 text-sm text-muted-foreground">{cap.description}</p>
                  </div>
                  {cap.href && (
                    <div className="mt-4 pt-2">
                      <Link
                        href={cap.href}
                        className="inline-flex items-center gap-1.5 text-sm font-semibold text-primary hover:underline"
                      >
                        Explore <icons.next size={16} aria-hidden="true" />
                      </Link>
                    </div>
                  )}
                </Card>
              );
            })}
          </div>
        </section>
      )}

      <section aria-labelledby="about-contact" className="grid items-start gap-6 lg:grid-cols-5">
        <Card className="space-y-6 lg:col-span-2">
          <CardHeader className="mb-0">
            <CardTitle id="about-contact">Contact details</CardTitle>
            <CardDescription>Reach our sales, custom print, and support teams.</CardDescription>
          </CardHeader>

          {hasContactDetails ? (
            <dl className="space-y-4 text-sm">
              {contact.email && (
                <div className="flex items-start gap-3">
                  <icons.mail size={18} className="mt-0.5 shrink-0 text-primary" aria-hidden="true" />
                  <div>
                    <dt className="font-medium text-muted-foreground">Email</dt>
                    <dd>
                      <a href={`mailto:${contact.email}`} className="font-semibold text-primary hover:underline">
                        {contact.email}
                      </a>
                    </dd>
                  </div>
                </div>
              )}

              {contact.phone && (
                <div className="flex items-start gap-3">
                  <icons.phone size={18} className="mt-0.5 shrink-0 text-primary" aria-hidden="true" />
                  <div>
                    <dt className="font-medium text-muted-foreground">Phone</dt>
                    <dd>
                      <a
                        href={`tel:${contact.phone.replace(/[^+\d]/g, "")}`}
                        className="font-semibold text-primary hover:underline"
                      >
                        {contact.phone}
                      </a>
                    </dd>
                  </div>
                </div>
              )}

              {(contact.city || contact.address) && (
                <div className="flex items-start gap-3">
                  <icons.location size={18} className="mt-0.5 shrink-0 text-primary" aria-hidden="true" />
                  <div>
                    <dt className="font-medium text-muted-foreground">Location</dt>
                    {contact.city && <dd className="font-medium text-foreground">{contact.city}</dd>}
                    {contact.address && (
                      <dd className="mt-0.5 whitespace-pre-line text-muted-foreground">{contact.address}</dd>
                    )}
                  </div>
                </div>
              )}

              {contact.support_hours && (
                <div className="flex items-start gap-3">
                  <icons.clock size={18} className="mt-0.5 shrink-0 text-primary" aria-hidden="true" />
                  <div>
                    <dt className="font-medium text-muted-foreground">Support hours</dt>
                    <dd className="font-medium text-foreground">{contact.support_hours}</dd>
                  </div>
                </div>
              )}

              {contact.gstin && (
                <div className="flex items-start gap-3">
                  <icons.invoices size={18} className="mt-0.5 shrink-0 text-primary" aria-hidden="true" />
                  <div>
                    <dt className="font-medium text-muted-foreground">GSTIN</dt>
                    <dd className="font-mono text-xs font-semibold text-foreground">{contact.gstin}</dd>
                  </div>
                </div>
              )}
            </dl>
          ) : (
            <p className="text-sm text-muted-foreground">
              Use the inquiry form or visit our{" "}
              <Link href="/support" className="font-semibold text-primary hover:underline">
                Support Center
              </Link>{" "}
              to reach our team.
            </p>
          )}

          {!!contact.social.length && (
            <div className="border-t border-border pt-4">
              <p className="mb-2 text-xs font-semibold uppercase tracking-wider text-muted-foreground">
                Follow us
              </p>
              <ul className="flex flex-wrap gap-2">
                {contact.social.map((item) => (
                  <li key={item.label}>
                    <a
                      href={item.href}
                      target="_blank"
                      rel="noopener noreferrer"
                      className={buttonVariants({ variant: "outline", size: "sm" })}
                    >
                      {item.label}
                      <icons.external size={14} aria-hidden="true" />
                    </a>
                  </li>
                ))}
              </ul>
            </div>
          )}

          <div className="border-t border-border pt-4 text-xs text-muted-foreground">
            Looking for our{" "}
            <Link href="/legal/shipping" className="text-primary hover:underline">Shipping</Link>,{" "}
            <Link href="/legal/returns" className="text-primary hover:underline">Returns</Link>,{" "}
            <Link href="/legal/privacy" className="text-primary hover:underline">Privacy</Link>, or{" "}
            <Link href="/legal/terms" className="text-primary hover:underline">Terms</Link> policies?
          </div>
        </Card>

        <div className="lg:col-span-3">
          <ContactInquiryForm />
        </div>
      </section>
    </div>
  );
}
