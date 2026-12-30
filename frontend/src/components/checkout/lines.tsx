import { ProductPicture } from "@/components/account/ProductPicture";
import { formatPrice, priceWithGst } from "@/lib/price";
import type { CartItem } from "@/services/catalog";
import type { CustomerOrderLine } from "@/services/responses";

/** One product in the summary, from the cart or, once it is placed, from the order. */
export interface SummaryLine {
  key: number;
  name: string;
  detail: string;
  quantity: number;
  /** With GST. */
  total: string;
  image: string;
  type: string;
  colour: string;
}

const detail = (...parts: (string | undefined)[]) => parts.filter(Boolean).join(", ");

export const fromCart = (item: CartItem): SummaryLine => ({
  key: item.line_id, name: item.product_name, detail: detail(item.title, item.personal_text && `“${item.personal_text}”`),
  quantity: item.quantity, total: priceWithGst(item.line_total_inr, item.gst_rate).toFixed(2), image: item.image_url ?? "", type: item.product_type ?? "", colour: item.colour_hex ?? "",
});

export const fromOrder = (line: CustomerOrderLine): SummaryLine => ({
  key: line.id, name: line.name, detail: detail(line.variant_title, line.personal_text && `“${line.personal_text}”`),
  quantity: line.quantity, total: priceWithGst(line.line_total_inr, line.gst_rate).toFixed(2), image: line.image_url, type: line.product_type, colour: "",
});

/** Filament lies ready; everything else that we print is made after the payment. */
export const isPrinted = (lines: SummaryLine[]) => lines.some((line) => line.type === "printed_product");

export function Lines({ lines }: { lines: SummaryLine[] }) {
  return (
    <ul aria-label="Products" className="space-y-4">
      {lines.map((line) => (
        <li key={line.key} className="flex items-center gap-3.5">
          <ProductPicture src={line.image} type={line.type} colour={line.colour} />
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
