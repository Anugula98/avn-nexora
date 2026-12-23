import { icons } from "@/components/ui/icons";
import type { StorefrontLink } from "@/services/storefront";
import { SiteLink } from "./SiteLink";

/** The message above the header, on every page. Without a link it is plain text. */
export function AnnouncementBar({ item }: { item: StorefrontLink }) {
  return (
    <div className="store-announcement">
      {item.href
        ? <SiteLink href={item.href}>{item.label}<icons.next size={16} aria-hidden="true" /></SiteLink>
        : <p>{item.label}</p>}
    </div>
  );
}
