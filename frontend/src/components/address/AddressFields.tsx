import { Field } from "@/components/ui/field";
import { Input } from "@/components/ui/input";
import { stateAfterPinChange } from "./pinState";
import { StateSelect } from "./StateSelect";
import type { DeliveryAddress } from "./useSavedAddresses";

/** The boxes of a delivery address. The PIN code comes before the state, because it fills it in. */
export function AddressFields({ value, onChange }: {
  value: DeliveryAddress;
  onChange: (changed: Partial<DeliveryAddress>) => void;
}) {
  const box = (name: keyof DeliveryAddress) => ({
    value: value[name],
    onChange: (event: React.ChangeEvent<HTMLInputElement | HTMLSelectElement>) => onChange({ [name]: event.target.value }),
  });
  return (
    <div className="grid gap-4 sm:grid-cols-2">
      <Field label="Recipient Name"><Input {...box("recipient_name")} autoComplete="name" maxLength={150} required /></Field>
      <Field label="Phone"><Input {...box("phone")} type="tel" autoComplete="tel" maxLength={20} required /></Field>
      <Field label="Address" className="sm:col-span-2"><Input {...box("line1")} autoComplete="address-line1" maxLength={255} required /></Field>
      <Field label="Apartment, suite or landmark (optional)" className="sm:col-span-2">
        <Input {...box("line2")} autoComplete="address-line2" maxLength={255} />
      </Field>
      <Field label="PIN Code">
        <Input
          value={value.pin_code} pattern="[1-9][0-9]{5}" title="6 digits, not starting with 0" inputMode="numeric"
          autoComplete="postal-code" maxLength={6} required
          onChange={(event) => {
            const pin = event.target.value;
            onChange({ pin_code: pin, state: stateAfterPinChange(value.pin_code, pin, value.state) });
          }}
        />
      </Field>
      <Field label="City"><Input {...box("city")} autoComplete="address-level2" maxLength={100} required /></Field>
      <Field label="State" className="sm:col-span-2"><StateSelect {...box("state")} required /></Field>
    </div>
  );
}
