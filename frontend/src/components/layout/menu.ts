import { icons, type LucideIcon } from "@/components/ui/icons";
import type { StorefrontLink } from "@/services/storefront";

/** Shop and the categories open a panel of picture cards. Other groups open a short list. */
export const hasCards = (item: StorefrontLink) => item.href === "/shop" || item.href.startsWith("/categories/");

/**
 * With one category on sale, the Shop panel would only repeat the item beside it. Shop is then a
 * plain link. It opens a panel again as soon as there is a second category.
 */
export function tidyMenu(links: StorefrontLink[]): StorefrontLink[] {
  return links.map((item) => {
    const only = item.href === "/shop" && item.children?.length === 1 ? item.children[0].href : null;
    return only && links.some((other) => other !== item && other.href === only) ? { ...item, children: [] } : item;
  });
}

/** "Filaments" → "filaments", but "3D Printers" → "3D printers" and "PETG" stays. */
const inSentence = (label: string) => label.replace(/\b[A-Z][a-z]+\b/g, (word) => word.toLowerCase());

/** The link to the page of the group itself. */
export function viewAll(item: StorefrontLink): StorefrontLink {
  return { label: `View all ${item.href === "/shop" ? "products" : inSentence(item.label)}`, href: item.href };
}

/** The question at the bottom left of a panel of cards. */
export function helpLink(item: StorefrontLink) {
  return item.href === "/shop"
    ? { question: "Need a part made for you?", label: "Get a custom 3D print", href: "/custom-print" }
    : { question: "Not sure which one to buy?", label: "Ask us", href: "/support" };
}

/** The links of a list. The group's own page comes first, unless staff put it in the list. */
export function listLinks(item: StorefrontLink): StorefrontLink[] {
  const children = item.children ?? [];
  return children.some((child) => child.href === item.href) ? children : [{ label: item.label, href: item.href }, ...children];
}

/** The icon and the colour of its tile, by the page that staff link to. */
const listIcons: Record<string, { icon: LucideIcon; tint: string } | undefined> = {
  "/support": { icon: icons.support, tint: "cyan" },
  "/orders": { icon: icons.orders, tint: "blue" },
  "/quotes": { icon: icons.quotations, tint: "indigo" },
  "/compare": { icon: icons.compare, tint: "violet" },
  "/services": { icon: icons.model, tint: "cyan" },
  "/custom-print": { icon: icons.customPrint, tint: "blue" },
  "/b2b": { icon: icons.corporate, tint: "indigo" },
  "/brands": { icon: icons.category, tint: "violet" },
};
export const listIcon = (href: string) => listIcons[href] ?? { icon: icons.info, tint: "slate" };
