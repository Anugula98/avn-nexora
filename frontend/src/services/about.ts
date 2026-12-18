import { apiRequest, apiUrl } from "@/services/api";
import { getServerApiBase } from "@/services/catalog";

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
  email: string;
  phone: string;
  city: string;
  address: string;
  gstin: string;
  support_hours: string;
  social: { label: string; href: string }[];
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

export function submitContactInquiry(payload: ContactInquiryPayload): Promise<ContactInquiryResponse> {
  return apiRequest<ContactInquiryResponse>("/cms/contact/", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}
