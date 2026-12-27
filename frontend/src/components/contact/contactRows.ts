import { icons, type LucideIcon } from "@/components/ui/icons";
import { WhatsAppIcon } from "@/components/ui/social-icons";
import type { IconType } from "react-icons";
import type { AboutContactInfo } from "@/services/about";

export interface ContactRow {
  name: string;
  value: string;
  icon: LucideIcon | IconType;
  href?: string;
  /** Opens another site, in a new tab. */
  outside?: boolean;
}

export const phoneHref = (phone: string) => `tel:${phone.replace(/[^+\d]/g, "")}`;

/** The city is not repeated when the address already names it. */
function placeOf(city: string, address: string): string {
  const named = city && address.toLowerCase().includes(city.split(",")[0].trim().toLowerCase());
  return [named ? "" : city, address].filter(Boolean).join("\n");
}

/** Each way to reach the shop, with the link that opens it. What is not set is left out. */
export function contactRows(contact: AboutContactInfo): ContactRow[] {
  const { email, phone, address, city, whatsapp } = contact;
  const map = address && `https://www.google.com/maps/search/?api=1&query=${encodeURIComponent(address)}`;
  const rows: ContactRow[] = [
    { name: "Email", value: email, icon: icons.mail, href: `mailto:${email}` },
    { name: "Phone", value: phone, icon: icons.phone, href: phoneHref(phone) },
    { name: "WhatsApp", value: whatsapp ? "Chat on WhatsApp" : "", icon: WhatsAppIcon, href: whatsapp?.href, outside: true },
    { name: "Location", value: placeOf(city, address), icon: icons.location, href: map || undefined, outside: true },
    { name: "Support hours", value: contact.support_hours, icon: icons.clock },
  ];
  return rows.filter((row) => row.value);
}
