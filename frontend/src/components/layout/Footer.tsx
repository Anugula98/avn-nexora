import Link from "next/link";
import { ContactList } from "@/components/contact/ContactList";
import { SocialLinks } from "@/components/contact/SocialLinks";
import { buildContact, type AboutContactInfo } from "@/services/about";
import type { StorefrontLink } from "@/services/storefront";
import { Brand } from "./Brand";

const standardFooter: StorefrontLink[] = [
  { label: "Shop", href: "/shop", children: [
    { label: "Home", href: "/" },
    { label: "All products", href: "/shop" },
    { label: "Wishlist", href: "/wishlist" },
    { label: "Cart", href: "/cart" },
  ] },
  { label: "Services", href: "/services", children: [
    { label: "All services", href: "/services" },
    { label: "Custom 3D Printing", href: "/custom-print" },
    { label: "Corporate Orders", href: "/b2b" },
  ] },
  { label: "Help", href: "/support", children: [
    { label: "Support", href: "/support" },
    { label: "My Quotations", href: "/quotes" },
    { label: "About Us", href: "/about" },
  ] },
];

const policies = [
  { label: "Shipping Policy", href: "/legal/shipping" },
  { label: "Returns & Refunds Policy", href: "/legal/returns" },
  { label: "Warranty Policy", href: "/legal/warranty" },
  { label: "Privacy Policy", href: "/legal/privacy" },
  { label: "Terms & Conditions", href: "/legal/terms" },
  { label: "Fair Shopping Declaration", href: "/legal/fair-shopping" },
];

function policyLinks(published?: string[] | null, company?: AboutContactInfo | null): StorefrontLink[] {
  const shown = policies.filter((item) => published?.includes(item.href.split("/").pop()!));
  // Only with an answer from the shop: the page has nothing to show without it.
  if (company?.email) shown.push({ label: "Seller Information", href: "/seller-information" });
  return shown;
}

/** While paying: help and the policies, nothing else. They open in a new tab, so the typed address stays. */
export function CheckoutFooter({ published, company }: { published?: string[] | null; company?: AboutContactInfo | null }) {
  const contact = company?.email ? company : buildContact();
  const link = "inline-flex min-h-11 items-center hover:text-foreground hover:underline";
  return (
    <footer className="border-t border-border text-sm text-muted-foreground">
      <div className="store-width flex flex-wrap items-center gap-x-6 py-5">
        {contact.phone && <a className={link} href={`tel:${contact.phone.replace(/[^+\d]/g, "")}`}>Need help? {contact.phone}</a>}
        {policyLinks(published, company).map((item) => (
          <a key={item.href} className={link} href={item.href} target="_blank" rel="noopener">{item.label}<span className="sr-only"> (opens a new tab)</span></a>
        ))}
      </div>
    </footer>
  );
}

export function Footer({ groups, published, company }: {
  groups?: StorefrontLink[];
  /** The policies that can be read now. Null when the shop could not ask: then no link shows. */
  published?: string[] | null;
  /** The seller details. Without them, what the build was given shows. */
  company?: AboutContactInfo | null;
}) {
  const shown = policyLinks(published, company);
  const links = groups?.length ? groups : standardFooter;
  const contact = company?.email ? company : buildContact();
  return (
    <footer className="store-footer">
      <div className="store-width">
        <div className="store-footer-grid">
          <div className="store-footer-about">
            <Brand />
            <p className="mb-3.5 text-muted-foreground">Imagine. Print. Create.</p>
            <p className="max-w-[18.75rem] text-[0.9375rem] text-muted-foreground">Pay by UPI, card, net banking or wallet through Razorpay.</p>
            <ContactList contact={contact} className="mt-4" />
            <SocialLinks place="footer" items={company?.social ?? []} className="mt-5" />
          </div>
          <nav aria-label="Footer" className="store-footer-columns">
            {links.map((group) => (
              <div key={group.href}>
                <Link className="store-footer-title" href={group.href}>{group.label}</Link>
                <ul>
                  {group.children?.map((item) => (
                    <li key={item.href}><Link href={item.href}>{item.label}</Link></li>
                  ))}
                </ul>
              </div>
            ))}
            {!!shown.length && (
              <div>
                <p className="store-footer-title">Policies</p>
                <ul aria-label="Policies">
                  {shown.map((item) => <li key={item.href}><Link href={item.href}>{item.label}</Link></li>)}
                </ul>
              </div>
            )}
          </nav>
        </div>
        <div className="store-footer-bottom">
          <div className="store-footer-row">
            <p>© {new Date().getFullYear()} {company?.company_name || "AVN Nexora"}</p>
            {company?.legal_names?.footer && <p>Legal name: {company.legal_names.footer}</p>}
            {contact.gstin && <p>GSTIN: {contact.gstin}</p>}
          </div>
        </div>
      </div>
    </footer>
  );
}
