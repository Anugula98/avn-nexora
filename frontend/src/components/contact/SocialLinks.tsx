import { createElement } from "react";
import { socialIcon } from "@/components/ui/social-icons";
import type { SocialLink } from "@/services/about";

/** Round buttons to the shop's social pages. YouTube's link also asks to subscribe. */
export function SocialLinks({ items, className }: { items: SocialLink[]; className?: string }) {
  if (!items.length) return null;
  return (
    <ul className={`social-links ${className ?? ""}`} aria-label="Social media">
      {items.map((item) => (
        <li key={item.label}>
          <a
            href={item.follow || item.href} target="_blank" rel="noopener noreferrer" title={item.label}
            aria-label={item.kind === "youtube" ? "Subscribe on YouTube" : item.kind ? `Follow us on ${item.label}` : item.label}
          >
            {createElement(socialIcon(item.kind), { size: 20, "aria-hidden": true })}
          </a>
        </li>
      ))}
    </ul>
  );
}
