import { Button } from "@/components/ui/button";
import type { Address } from "@/services/auth";
import { Choice } from "./Choice";

/** The customer's saved addresses as cards, and one card for a new address. */
export function SavedAddressChoice({ saved, chosen, onChoose, onEdit }: {
  saved: Address[];
  /** Undefined while the customer types a new address. */
  chosen?: Address;
  onChoose: (address?: Address) => void;
  onEdit: (address: Address) => void;
}) {
  return (
    <fieldset>
      <legend className="sr-only">Saved delivery address</legend>
      <div className="grid gap-3 sm:grid-cols-2 sm:gap-4">
        {saved.map((address) => (
          <Choice
            key={address.id} name="chk-address" checked={chosen?.id === address.id} onPick={() => onChoose(address)}
            title={`${address.label}${address.is_default ? " (default)" : ""}`}
            text={[address.recipient_name, address.line1, address.line2, `${address.city} ${address.pin_code}`].filter(Boolean).join(", ")}
            action={<Button type="button" variant="ghost" size="sm" className="m-1.5 shrink-0 text-primary underline underline-offset-4" aria-label={`Edit ${address.label}`} onClick={() => onEdit(address)}>Edit</Button>}
          />
        ))}
        <Choice name="chk-address" checked={!chosen} onPick={() => onChoose()} title="A new address" text="Type another delivery address" />
      </div>
    </fieldset>
  );
}
