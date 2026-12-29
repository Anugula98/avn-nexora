import type { Address } from "@/services/auth";
import { Choice } from "./Choice";

/** The customer's saved addresses as cards, and one card for a new address. */
export function SavedAddressChoice({ saved, chosen, onChoose }: {
  saved: Address[];
  /** Undefined while the customer types a new address. */
  chosen?: Address;
  onChoose: (address?: Address) => void;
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
          />
        ))}
        <Choice name="chk-address" checked={!chosen} onPick={() => onChoose()} title="A new address" text="Type another delivery address" />
      </div>
    </fieldset>
  );
}
