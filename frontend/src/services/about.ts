import { apiRequest, apiUrl } from "@/services/api";
import { getServerApiBase } from "@/services/catalog";
import { siteDetails } from "@/lib/site";

export interface AboutCapability {
  icon?: string;
  title: string;
  description: string;
  href: string;
}

export interface AboutHighlight {
  icon?: string;
  title: string;
  description: string;
}

export interface AboutStat {
  label: string;
  value: string;
}

export interface AboutContactInfo {
  /** From the seller details. Missing while an older API still answers. */
  company_name?: string;
  email: string;
  phone: string;
  city: string;
  address: string;
  gstin: string;
  support_hours: string;
  social: { label: string; href: string }[];
}

export interface AboutPicture { src: string; srcset: string; alt: string }

/** What is written on the About page in Wagtail. */
export interface AboutPageText {
  seo_title: string;
  seo_description: string;
  hero_title: string;
  hero_text: string;
  /** Null until a picture is chosen: the shop then shows its own. */
  hero_picture: AboutPicture | null;
  who_title: string;
  who_html: string;
  who_picture: AboutPicture | null;
  points: string[];
  services: { title: string; text: string; link_label: string; href: string; picture: AboutPicture | null }[];
}

export interface AboutPayload {
  title: string;
  tagline: string;
  subtitle: string;
  story: string;
  seo_title: string;
  seo_description: string;
  canonical_url: string;
  contact: AboutContactInfo;
  capabilities: AboutCapability[];
  highlights: AboutHighlight[];
  stats?: AboutStat[];
  page?: AboutPageText;
  structured_data?: Record<string, unknown>;
}

export interface ContactInquiryPayload {
  name: string;
  email: string;
  phone?: string;
  topic: "general" | "custom_print" | "b2b" | "support";
  subject: string;
  message: string;
}

export interface ContactInquiryResponse {
  ticket_number: string;
  status: string;
  message: string;
}

export async function getAboutData(): Promise<AboutPayload | null> {
  try {
    const res = await fetch(apiUrl(getServerApiBase(), "/cms/about/"), {
      signal: AbortSignal.timeout(3500),
      cache: "no-store",
    });
    if (!res.ok) return null;
    return (await res.json()) as AboutPayload;
  } catch {
    return null;
  }
}

/** How to reach us, for the pages that show it. A detail that is not set is empty. */
export async function getContact(): Promise<{ email: string; hours: string }> {
  const contact = (await getAboutData())?.contact;
  return { email: contact?.email || siteDetails().email, hours: contact?.support_hours ?? "" };
}

export function submitContactInquiry(payload: ContactInquiryPayload): Promise<ContactInquiryResponse> {
  return apiRequest<ContactInquiryResponse>("/cms/contact/", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}
