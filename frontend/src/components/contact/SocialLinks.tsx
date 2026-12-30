import { createElement } from "react";
import { socialIcon } from "@/components/ui/social-icons";
import type { SocialLink } from "@/services/about";

/** Without places, from an older API, a link shows where it always did. */
const USUAL = ["footer", "about"];

/** Round buttons to the social pages that staff chose for this place. YouTube's link also asks to subscribe. */
export function SocialLinks({ items: all, place, className }: { items: SocialLink[]; place: "footer" | "about" | "support"; className?: string }) {
  const items = all.filter((item) => (item.places ?? USUAL).includes(place));
  if (!items.length) return null;
  return (
    <ul className={`social-links ${className ?? ""}`} aria-label="Social media">
      {items.map((item) => (
        <li key={item.href}>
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
