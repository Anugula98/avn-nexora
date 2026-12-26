"use client";

// The fields of the filter form. In the browser, because Field joins its label to the control inside it.
import { Field } from "@/components/ui/field";
import { Input } from "@/components/ui/input";
import { Select } from "@/components/ui/select";

export interface Choice { value: string; label: string }

export function Keyword({ value }: { value?: string }) {
  return <Field label="Keyword or SKU"><Input name="q" defaultValue={value} maxLength={100} /></Field>;
}

/** A dropdown, or nothing when there is no choice to make: fewer than two values and none chosen. */
export function Choose({ name, label, any = "Any", options, value }: {
  name: string;
  label: string;
  any?: string;
  options: (Choice | string)[];
  value?: string;
}) {
  const items = options.map((option) => typeof option === "string" ? { value: option, label: option } : option);
  if (value && !items.some((item) => item.value === value)) items.unshift({ value, label: value });
  if (items.length < 2 && !value) return null;
  return (
    <Field label={label}>
      <Select name={name} defaultValue={value ?? ""}>
        <option value="">{any}</option>
        {items.map((item) => <option key={item.value} value={item.value}>{item.label}</option>)}
      </Select>
    </Field>
  );
}

export function FromTo({ label, from, to }: {
  label: string;
  from: { name: string; value?: string; hint?: number };
  to: { name: string; value?: string; hint?: number };
}) {
  return (
    <fieldset className="min-w-0">
      <legend className="mb-1 text-sm font-medium">{label}</legend>
      <div className="grid grid-cols-2 gap-2">
        {([["from", "Min", from], ["to", "Max", to]] as const).map(([word, short, box]) => (
          <Input
            key={word} type="number" min={0} step="any" name={box.name} defaultValue={box.value}
            aria-label={`${label} ${word}`} placeholder={String(box.hint ?? short)}
          />
        ))}
      </div>
    </fieldset>
  );
}
