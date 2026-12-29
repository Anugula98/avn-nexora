import type { AboutContactInfo } from "@/services/about";

/**
 * Public business details and social-preview defaults. Every value is optional: a detail that is
 * not configured is left out of the page, never replaced by a placeholder. NEXT_PUBLIC_* values
 * are read at build time, so each one is also a build argument in the Dockerfile. Social media pages
 * are not here: they come only from the backend.
 */
function clean(value: string | undefined): string {
  return value?.trim() ?? "";
}

export function siteDetails() {
  const threshold = Number(clean(process.env.NEXT_PUBLIC_FREE_SHIPPING_THRESHOLD));
  return {
    email: clean(process.env.NEXT_PUBLIC_CONTACT_EMAIL),
    phone: clean(process.env.NEXT_PUBLIC_CONTACT_PHONE),
    city: clean(process.env.NEXT_PUBLIC_CONTACT_CITY),
    gstin: clean(process.env.NEXT_PUBLIC_GSTIN),
    freeShippingThreshold: Number.isFinite(threshold) && threshold > 0 ? threshold : null,
  };
}

/** Organization and WebSite structured data for the home page. */
export function siteJsonLd(siteUrl: string, description?: string, company?: AboutContactInfo | null) {
  const origin = new URL(siteUrl).origin;
  const { email, phone, city } = company?.email ? company : siteDetails();
  const social = company?.social ?? [];
  const street = company?.address;
  return {
    "@context": "https://schema.org",
    "@graph": [
      {
        "@type": "Organization",
        "@id": `${origin}/#organization`,
        name: company?.company_name || "AVN Nexora",
        legalName: company?.legal_names?.search || undefined,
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
