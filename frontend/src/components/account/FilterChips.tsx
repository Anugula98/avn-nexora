import { cn } from "@/lib/utils";

export interface Group<Item> { name: string; items: Item[] }

/** "All", then one group for each set of statuses that has records in it. */
export function groupByStatus<Item extends { status: string }>(items: Item[], groups: { name: string; statuses: string[] }[]): Group<Item>[] {
  return [
    { name: "All", items },
    ...groups.map(({ name, statuses }) => ({ name, items: items.filter((item) => statuses.includes(item.status)) })),
  ].filter((group) => group.items.length);
}

/** The round buttons above a list: each shows one group of the records. */
export function FilterChips({ label, groups, chosen, onChoose }: {
  label: string;
  groups: Group<unknown>[];
  chosen: string;
  onChoose: (name: string) => void;
}) {
  return (
    <div role="group" aria-label={label} className="flex flex-wrap gap-2">
      {groups.map(({ name, items }) => (
        <button
          key={name} type="button" aria-pressed={name === chosen} onClick={() => onChoose(name)}
          className={cn("min-h-11 rounded-full border px-4 text-sm font-semibold", name === chosen ? "border-primary bg-primary/10 text-primary" : "border-input text-muted-foreground hover:text-foreground")}
        >
          {name} ({items.length})
        </button>
      ))}
    </div>
  );
}
