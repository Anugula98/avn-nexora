import Link from "next/link";
import { siteDetails } from "@/lib/site";
import type { StorefrontLink } from "@/services/storefront";
import { Brand } from "./Brand";

const standardFooter: StorefrontLink[] = [
  { label: "Shop", href: "/shop", children: [
    { label: "All products", href: "/shop" },
    { label: "Wishlist", href: "/wishlist" },
    { label: "Cart", href: "/cart" },
  ] },
  { label: "Services", href: "/custom-print", children: [
    { label: "Custom 3D Printing", href: "/custom-print" },
    { label: "Corporate Orders", href: "/b2b" },
    { label: "Compare Products", href: "/compare" },
  ] },
  { label: "Help", href: "/support", children: [
    { label: "Support", href: "/support" },
    { label: "My Quotations", href: "/quotes" },
    { label: "Order History", href: "/orders" },
    { label: "About Us", href: "/about" },
  ] },
];

const policies = [
  { label: "Shipping", href: "/legal/shipping" },
  { label: "Returns", href: "/legal/returns" },
  { label: "Warranty", href: "/legal/warranty" },
  { label: "Privacy", href: "/legal/privacy" },
  { label: "Terms", href: "/legal/terms" },
];

export function Footer({ groups, published, contactEmail }: {
  groups?: StorefrontLink[];
  /** The policies that can be read now. Null when the shop could not ask: then no link shows. */
  published?: string[] | null;
  /** From the About settings, when the build has no address of its own. */
  contactEmail?: string;
}) {
  const shown = policies.filter((item) => published?.includes(item.href.split("/").pop()!));
  const links = groups?.length ? groups : standardFooter;
  const { phone, city, gstin, social, ...site } = siteDetails();
  const email = site.email || contactEmail;
  return (
    <footer className="store-footer">
      <div className="store-width">
        <div className="store-footer-grid">
          <div className="store-footer-about">
            <Brand />
            <p className="mb-3.5 text-muted-foreground">Imagine. Print. Create.</p>
            <p className="max-w-[18.75rem] text-[0.9375rem] text-muted-foreground">Pay by UPI, card, net banking or wallet through Razorpay.</p>
            {(email || phone || city) && (
              <address className="store-footer-row mt-3 text-[0.9375rem] text-muted-foreground">
                {email && <a href={`mailto:${email}`}>{email}</a>}
                {phone && <a href={`tel:${phone.replace(/[^+\d]/g, "")}`}>{phone}</a>}
                {city && <span>{city}</span>}
              </address>
            )}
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
            {!!social.length && (
              <div>
                <p className="store-footer-title">Follow us</p>
                <ul aria-label="Social media">
                  {social.map((item) => (
                    <li key={item.label}><a href={item.href} target="_blank" rel="noopener noreferrer">{item.label}</a></li>
                  ))}
                </ul>
              </div>
            )}
          </nav>
        </div>
        <div className="store-footer-bottom">
          <div className="store-footer-row">
            <p>© {new Date().getFullYear()} AVN Nexora</p>
            {gstin && <p>GSTIN: {gstin}</p>}
          </div>
        </div>
      </div>
    </footer>
  );
}
