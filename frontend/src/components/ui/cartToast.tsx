import { ProductPicture } from "@/components/account/ProductPicture";
import { NEUTRAL_COLOUR } from "@/components/catalog/mapProduct";
import { isOrderingPaused } from "@/lib/ordering";
import { formatPrice, sumWithGst } from "@/lib/price";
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
    note: pieces ? `${pieces} of this in your cart. Cart total: ${formatPrice(sumWithGst(cart.items))}` : undefined,
    picture: pieces ? <ProductPicture src={lines[0].image_url} type={lines[0].product_type} colour={lines[0].colour_hex || NEUTRAL_COLOUR} /> : undefined,
    link: { label: "View cart", href: "/cart" },
    action: isOrderingPaused() ? undefined : { label: "Checkout", href: "/checkout" },
    more: pieces ? <CartSuggestions cart={cart} added={lines[0]} /> : undefined,
    quiet,
  });
}
