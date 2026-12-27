import type { AboutContactInfo } from "@/services/about";

/**
 * Public business details and social-preview defaults. Every value is optional: a detail that is
 * not configured is left out of the page, never replaced by a placeholder. NEXT_PUBLIC_* values
 * are read at build time, so each one is also a build argument in the Dockerfile.
 */
function clean(value: string | undefined): string {
  return value?.trim() ?? "";
}

/** Only absolute web addresses are rendered as links. */
function webUrl(value: string | undefined): string {
  const url = clean(value);
  return /^https?:\/\//i.test(url) ? url : "";
}

export function siteDetails() {
  const threshold = Number(clean(process.env.NEXT_PUBLIC_FREE_SHIPPING_THRESHOLD));
  return {
    email: clean(process.env.NEXT_PUBLIC_CONTACT_EMAIL),
    phone: clean(process.env.NEXT_PUBLIC_CONTACT_PHONE),
    city: clean(process.env.NEXT_PUBLIC_CONTACT_CITY),
    gstin: clean(process.env.NEXT_PUBLIC_GSTIN),
    freeShippingThreshold: Number.isFinite(threshold) && threshold > 0 ? threshold : null,
    social: [
      { label: "Instagram", href: webUrl(process.env.NEXT_PUBLIC_SOCIAL_INSTAGRAM) },
      { label: "YouTube", href: webUrl(process.env.NEXT_PUBLIC_SOCIAL_YOUTUBE) },
      { label: "LinkedIn", href: webUrl(process.env.NEXT_PUBLIC_SOCIAL_LINKEDIN) },
      { label: "Facebook", href: webUrl(process.env.NEXT_PUBLIC_SOCIAL_FACEBOOK) },
      { label: "X", href: webUrl(process.env.NEXT_PUBLIC_SOCIAL_X) },
    ].filter((item) => item.href),
  };
}

/** Organization and WebSite structured data for the home page. */
export function siteJsonLd(siteUrl: string, description?: string, company?: AboutContactInfo | null) {
  const origin = new URL(siteUrl).origin;
  const { social, ...site } = siteDetails();
  const { email, phone, city } = company?.email ? company : site;
  const street = company?.address;
  return {
    "@context": "https://schema.org",
    "@graph": [
      {
        "@type": "Organization",
        "@id": `${origin}/#organization`,
        name: company?.company_name || "AVN Nexora",
        url: origin,
        description: description || undefined,
        email: email || undefined,
        telephone: phone || undefined,
        address: city || street
          ? { "@type": "PostalAddress", streetAddress: street || undefined, addressLocality: city || undefined, addressCountry: "IN" }
          : undefined,
        sameAs: social.length ? social.map((item) => item.href) : undefined,
      },
      {
        "@type": "WebSite",
        "@id": `${origin}/#website`,
        name: "AVN Nexora",
        url: origin,
        publisher: { "@id": `${origin}/#organization` },
        potentialAction: {
          "@type": "SearchAction",
          target: { "@type": "EntryPoint", urlTemplate: `${origin}/search?q={search_term_string}` },
          "query-input": "required name=search_term_string",
        },
      },
    ],
  };
}
