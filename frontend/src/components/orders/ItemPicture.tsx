import { FallbackImage } from "@/components/media/FallbackImage";
import { icons, productTypeIcons } from "@/components/ui/icons";
import { resolvePublicBackendUrl } from "@/services/api";
import type { CustomerOrderLine } from "@/services/responses";

/** The picture of an ordered item, or the icon of its kind. `more` counts the other items. */
export function ItemPicture({ line, more = 0 }: { line?: CustomerOrderLine; more?: number }) {
  // A line without a product is a custom print.
  const Icon = line ? productTypeIcons[line.product_type || "service"] ?? icons.orders : icons.orders;
  const icon = <Icon size={24} className="text-primary" aria-hidden="true" />;
  return (
    <span className="relative grid size-20 shrink-0 place-items-center overflow-hidden rounded-md bg-muted">
      {line?.image_url
        ? <FallbackImage src={resolvePublicBackendUrl(line.image_url)} alt="" loading="lazy" className="size-full object-cover" fallback={icon} />
        : icon}
      {more > 0 && (
        <span className="absolute bottom-1 right-1 rounded-sm bg-background px-1.5 text-sm font-semibold text-foreground">
          +{more}<span className="sr-only"> more {more === 1 ? "item" : "items"}</span>
        </span>
      )}
    </span>
  );
}
