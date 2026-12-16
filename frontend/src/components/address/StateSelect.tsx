import { cn } from "@/lib/utils";
import { STATES } from "./states";

/** State dropdown for every address form. A typed name with a typo would be refused by the server. */
export function StateSelect({ className, value, ...props }: Omit<React.ComponentProps<"select">, "value"> & { value: string }) {
  return (
    <select
      autoComplete="address-level1"
      value={value}
      className={cn(
        "h-10 w-full min-w-0 rounded-md border border-border bg-surface px-2 text-sm text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary",
        className,
      )}
      {...props}
    >
      <option value="">Select state</option>
      {/* Keep showing an older spelling, instead of a blank box that hides it. */}
      {value && !STATES.includes(value) && <option value={value}>{value}</option>}
      {STATES.map((name) => <option key={name} value={name}>{name}</option>)}
    </select>
  );
}
