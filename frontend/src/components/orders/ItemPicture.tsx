import { Picture } from "@/components/account/Picture";
import { icons, productTypeIcons } from "@/components/ui/icons";
import type { CustomerOrderLine } from "@/services/responses";

/** The picture of an ordered item, or the icon of its kind. A line without a product is a custom print. */
export function ItemPicture({ line, more }: { line?: CustomerOrderLine; more?: number }) {
  const icon = line && productTypeIcons[line.product_type || "service"];
  return <Picture src={line?.image_url} icon={icon || icons.orders} more={more} />;
}
