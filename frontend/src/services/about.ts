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

export interface SocialLink {
  label: string;
  href: string;
  /** "instagram", "youtube"... Empty for a network the shop has no icon for. */
  kind?: string;
  /** Where the button leads: for YouTube, the channel with its Subscribe question. */
  follow?: string;
  /** The pages where staff want it. Missing while an older API still answers. */
  places?: string[];
}

export interface WhatsAppChat { href: string; number: string; message: string }

export interface AboutContactInfo {
  /** From the seller details. Missing while an older API still answers. */
  company_name?: string;
  /** The seller's legal name for each place where staff chose to show it, else empty. */
  legal_names?: { footer: string; about: string; search: string };
  email: string;
  phone: string;
  city: string;
  address: string;
  gstin: string;
  support_hours: string;
  social: SocialLink[];
  /** Null when no number is set, or staff switched the button off. */
  whatsapp?: WhatsAppChat | null;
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

/** The details that the build was given, for when the API does not answer. No social media pages: only the backend knows which are active. */
export function buildContact(): AboutContactInfo {
  const { email, phone, city, gstin } = siteDetails();
  return { email, phone, city, gstin, social: [], address: "", support_hours: "" };
}

/** How to reach us, for the pages that show it. A detail that is not set is empty. */
export async function getContact(): Promise<AboutContactInfo> {
  return (await getAboutData())?.contact ?? buildContact();
}

export function submitContactInquiry(payload: ContactInquiryPayload): Promise<ContactInquiryResponse> {
  return apiRequest<ContactInquiryResponse>("/cms/contact/", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}
