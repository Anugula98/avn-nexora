import { icons } from "@/components/ui/icons";
import { Brand } from "./Brand";

/** The header while paying: no menu and no search, so that nothing leads away from the order. */
export function CheckoutHeader() {
  return (
    <header className="border-b border-border">
      <div className="store-width flex min-h-[4.75rem] items-center justify-between gap-4">
        <Brand mark />
        <p className="flex items-center gap-2 text-right text-sm font-semibold">
          <icons.securePayment size={20} className="shrink-0 text-success" aria-hidden="true" />Secure checkout
        </p>
      </div>
    </header>
  );
}
