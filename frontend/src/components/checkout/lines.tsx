import { Picture } from "@/components/account/Picture";
import { SpoolPicture } from "@/components/catalog/SpoolPicture";
import { icons, productTypeIcons } from "@/components/ui/icons";
import { formatPrice } from "@/lib/price";
import type { CartItem } from "@/services/catalog";
import type { CustomerOrderLine } from "@/services/responses";

/** One product in the summary, from the cart or, once it is placed, from the order. */
export interface SummaryLine {
  key: number;
  name: string;
  detail: string;
  quantity: number;
  total: string;
  image: string;
  type: string;
  colour: string;
}

const detail = (...parts: (string | undefined)[]) => parts.filter(Boolean).join(", ");

export const fromCart = (item: CartItem): SummaryLine => ({
  key: item.line_id, name: item.product_name, detail: detail(item.title, item.personal_text && `“${item.personal_text}”`),
  quantity: item.quantity, total: item.line_total_inr, image: item.image_url ?? "", type: item.product_type ?? "", colour: item.colour_hex ?? "",
});

export const fromOrder = (line: CustomerOrderLine): SummaryLine => ({
  key: line.id, name: line.name, detail: detail(line.variant_title, line.personal_text && `“${line.personal_text}”`),
  quantity: line.quantity, total: line.line_total_inr, image: line.image_url, type: line.product_type, colour: "",
});

/** Filament lies ready; everything else that we print is made after the payment. */
export const isPrinted = (lines: SummaryLine[]) => lines.some((line) => line.type === "printed_product");

export function Lines({ lines }: { lines: SummaryLine[] }) {
  return (
    <ul aria-label="Products" className="space-y-4">
      {lines.map((line) => (
        <li key={line.key} className="flex items-center gap-3.5">
          {!line.image && line.type === "filament" && line.colour ? (
            <span className="grid size-20 shrink-0 place-items-center overflow-hidden rounded-md bg-muted"><SpoolPicture colour={line.colour} /></span>
          ) : <Picture src={line.image} icon={productTypeIcons[line.type] ?? icons.orders} />}
          <div className="min-w-0 flex-1">
            <p className="break-words font-semibold">{line.name}</p>
            <p className="break-words text-sm text-muted-foreground">{detail(line.detail, `quantity ${line.quantity}`)}</p>
          </div>
          <p className="font-semibold tabular-nums">{formatPrice(line.total)}</p>
        </li>
      ))}
    </ul>
  );
}
