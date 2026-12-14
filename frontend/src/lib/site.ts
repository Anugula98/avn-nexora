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

const CLOUDINARY_IMAGES = "https://res.cloudinary.com/venkat1998/image/upload";
// Raise this after adding or replacing one of these pictures. Cloudinary's CDN remembers its answer
// for an address, "not found" included, so visitors only get the new picture at a new address.
const IMAGE_VERSION = "v2";

export const SHARE_IMAGE = {
  url: `${CLOUDINARY_IMAGES}/f_auto,q_auto,w_1200,h_630,c_fill/${IMAGE_VERSION}/avn-nexora/CMS/og-share.png`,
  width: 1200,
  height: 630,
  alt: "AVN Nexora: 3D printing and custom manufacturing",
};

export function categoryImageUrl(slug: string): string {
  return `${CLOUDINARY_IMAGES}/f_auto,q_auto,c_fill,w_480,h_480/${IMAGE_VERSION}/avn-nexora/categories/${slug}.png`;
}

/** Organization and WebSite structured data for the home page. */
export function siteJsonLd(siteUrl: string, description?: string) {
  const origin = new URL(siteUrl).origin;
  const { email, phone, city, social } = siteDetails();
  return {
    "@context": "https://schema.org",
    "@graph": [
      {
        "@type": "Organization",
        "@id": `${origin}/#organization`,
        name: "AVN Nexora",
        url: origin,
        description: description || undefined,
        email: email || undefined,
        telephone: phone || undefined,
        address: city
          ? { "@type": "PostalAddress", addressLocality: city, addressCountry: "IN" }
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
