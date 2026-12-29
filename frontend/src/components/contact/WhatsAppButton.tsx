"use client";

import { usePathname } from "next/navigation";
import { WhatsAppIcon } from "@/components/ui/social-icons";
import type { WhatsAppChat } from "@/services/about";

/** Not where it would cover the way to a payment, and not on the staff pages. */
const HIDDEN = ["/cart", "/checkout", "/admin"];

/** The round button at the bottom of every page. On a product page the message names the product. */
export function WhatsAppButton({ chat, siteUrl }: { chat?: WhatsAppChat | null; siteUrl?: string }) {
  const pathname = usePathname();
  if (!chat || HIDDEN.some((path) => pathname === path || pathname?.startsWith(`${path}/`))) return null;
  const onProduct = Boolean(pathname?.startsWith("/products/"));
  const page = siteUrl && onProduct ? `${siteUrl.replace(/\/$/, "")}${pathname}` : "";
  const href = page
    ? `https://wa.me/${chat.number}?text=${encodeURIComponent([chat.message, page].filter(Boolean).join("\n"))}`
    : chat.href;
  return (
    <a className="whatsapp-button" data-product={onProduct || undefined} href={href} target="_blank" rel="noopener noreferrer" aria-label="Chat with us on WhatsApp">
      <WhatsAppIcon size={24} aria-hidden="true" />
    </a>
  );
}
