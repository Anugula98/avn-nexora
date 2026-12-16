import { Select } from "@/components/ui/select";
import { STATES } from "./states";

/** State dropdown for every address form. A typed name with a typo would be refused by the server. */
export function StateSelect({ value, ...props }: Omit<React.ComponentProps<"select">, "value"> & { value: string }) {
  return (
    <Select autoComplete="address-level1" value={value} {...props}>
      <option value="">Select state</option>
      {/* Keep showing an older spelling, instead of a blank box that hides it. */}
      {value && !STATES.includes(value) && <option value={value}>{value}</option>}
      {STATES.map((name) => <option key={name} value={name}>{name}</option>)}
    </Select>
  );
}
