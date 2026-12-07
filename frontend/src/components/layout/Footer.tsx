import Link from "next/link";
import { Layers3 } from "lucide-react";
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
    { label: "Support", href: "/support" },
  ] },
];

export function Footer({ groups }: { groups?: StorefrontLink[] }) {
  const links = groups?.length ? groups : standardFooter;
  return (
    <footer className="store-footer">
      <div className="store-width">
        <div className="store-footer-grid">
          <div>
            <Link href="/" className="store-brand">
              <span className="store-brand-mark"><Layers3 size={23} aria-hidden="true" /></span>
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
        <div className="store-footer-bottom">© AVN Nexora</div>
      </div>
    </footer>
  );
}
