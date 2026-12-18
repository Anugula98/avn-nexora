import Link from "next/link";
import { icons } from "@/components/ui/icons";
import { siteDetails } from "@/lib/site";
import type { StorefrontLink } from "@/services/storefront";

const standardFooter: StorefrontLink[] = [
  { label: "Shop", href: "/shop", children: [
    { label: "Browse products", href: "/shop" },
    { label: "Compare products", href: "/compare" },
    { label: "Custom 3D printing", href: "/custom-print" },
  ] },
  { label: "Customer", href: "/account", children: [
    { label: "Sign In", href: "/login" },
    { label: "Register", href: "/register" },
    { label: "Orders", href: "/orders" },
    { label: "About Us", href: "/about" },
    { label: "Support", href: "/support" },
  ] },
];

const policies = [
  { label: "Shipping", href: "/legal/shipping" },
  { label: "Returns", href: "/legal/returns" },
  { label: "Privacy", href: "/legal/privacy" },
  { label: "Terms", href: "/legal/terms" },
];

export function Footer({ groups, published }: {
  groups?: StorefrontLink[];
  /** The policies that can be read now. Null when the shop could not ask: then every link stays. */
  published?: string[] | null;
}) {
  const shown = policies.filter((item) => !published || published.includes(item.href.split("/").pop()!));
  const links = groups?.length ? groups : standardFooter;
  const { email, phone, city, gstin, social } = siteDetails();
  return (
    <footer className="store-footer">
      <div className="store-width">
        <div className="store-footer-grid">
          <div>
            <Link href="/" className="store-brand">
              <span className="store-brand-mark"><icons.logo size={24} aria-hidden="true" /></span>
              <span>AVN <strong>Nexora</strong></span>
            </Link>
            <p className="mt-4 text-xs font-semibold tracking-widest text-muted-foreground">PRINT • INNOVATE • EXPLORE</p>
          </div>
          <nav aria-label="Footer">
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
          </nav>
        </div>
        <div className="store-footer-bottom">
          {(email || phone || city) && (
            <address className="store-footer-row">
              {email && <a href={`mailto:${email}`}>{email}</a>}
              {phone && <a href={`tel:${phone.replace(/[^+\d]/g, "")}`}>{phone}</a>}
              {city && <span>{city}</span>}
            </address>
          )}
          {!!shown.length && (
            <ul className="store-footer-row" aria-label="Policies">
              {shown.map((item) => <li key={item.href}><Link href={item.href}>{item.label}</Link></li>)}
            </ul>
          )}
          {!!social.length && (
            <ul className="store-footer-row" aria-label="Social media">
              {social.map((item) => (
                <li key={item.label}><a href={item.href} target="_blank" rel="noopener noreferrer">{item.label}</a></li>
              ))}
            </ul>
          )}
          <p>Pay by UPI, card, net banking or wallet through Razorpay.</p>
          <div className="store-footer-row">
            <p>© {new Date().getFullYear()} AVN Nexora</p>
            {gstin && <p>GSTIN: {gstin}</p>}
          </div>
        </div>
      </div>
    </footer>
  );
}
