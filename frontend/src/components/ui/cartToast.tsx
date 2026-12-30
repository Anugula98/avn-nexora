import { Picture } from "@/components/account/Picture";
import { icons, productTypeIcons } from "@/components/ui/icons";
import { isOrderingPaused } from "@/lib/ordering";
import { formatPrice } from "@/lib/price";
import type { CartSummary } from "@/services/catalog";
import { CartSuggestions } from "./CartSuggestions";
import { toast } from "./toast";

/** The parts of a product's name, such as the product and its colour. Empty ones are left out. */
type Name = (string | false | undefined)[];

export const addedText = (name: Name) => `Added ${name.filter(Boolean).join(", ")} successfully to the cart.`;

/** The popup after adding a product: its picture, how many the cart has now, and where to go. */
export function cartToast(cart: CartSummary, variantId: number, name: Name, quiet = false) {
  const lines = cart.items?.filter((item) => item.variant_id === variantId) ?? [];
  const pieces = lines.reduce((sum, line) => sum + line.quantity, 0);
  toast({
    text: addedText(name),
    note: pieces ? `${pieces} in your cart. Cart total: ${formatPrice(cart.subtotal_inr)}` : undefined,
    picture: pieces ? <Picture src={lines[0].image_url} icon={productTypeIcons[lines[0].product_type ?? ""] ?? icons.orders} /> : undefined,
    link: { label: "View cart", href: "/cart" },
    action: isOrderingPaused() ? undefined : { label: "Checkout", href: "/checkout" },
    more: pieces ? <CartSuggestions cart={cart} added={lines[0]} /> : undefined,
    quiet,
  });
}
