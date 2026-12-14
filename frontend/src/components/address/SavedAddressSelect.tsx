import type { Address } from "@/services/auth";
import { type DeliveryAddress, deliveryAddress, findSaved } from "./useSavedAddresses";

/** Lets a signed-in customer fill a delivery form from a saved address. */
export function SavedAddressSelect({ saved, error, current, onSelect }: {
  saved: Address[] | null;
  error: string | null;
  current: DeliveryAddress;
  onSelect: (address: DeliveryAddress) => void;
}) {
  if (error && !saved) {
    return <p role="status" className="text-sm text-muted-foreground">Your saved addresses could not be loaded. You can still type the address.</p>;
  }
  if (!saved?.length) return null;
  return (
    <label className="grid gap-1 text-sm font-semibold">
      Saved delivery address
      <select
        className="h-10 rounded-md border border-border bg-surface px-2"
        value={findSaved(saved, current)?.id ?? ""}
        onChange={(event) => {
          const address = saved.find((entry) => String(entry.id) === event.target.value);
          if (address) onSelect(deliveryAddress(address));
        }}
      >
        <option value="">Enter an address</option>
        {saved.map((address) => (
          <option key={address.id} value={address.id}>
            {address.label} · {address.line1}, {address.city} {address.pin_code}{address.is_default ? " (default)" : ""}
          </option>
        ))}
      </select>
    </label>
  );
}
