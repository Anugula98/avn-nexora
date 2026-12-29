import { factIcons, icons, type LucideIcon } from "@/components/ui/icons";
import type { Product } from "@/services/catalog";

export const panelTitle = "text-2xl font-bold leading-tight tracking-[-0.02em]";

const factColours = [
  "text-[#0b7f99] dark:text-[#22d3f5]", "text-[#1f5fc4] dark:text-[#6fa8ff]",
  "text-[#5140c9] dark:text-[#9f8cff]", "text-[#8a35d0] dark:text-[#c58bff]",
];

/** Up to four short facts with icons. */
export function KeyFacts({ facts }: { facts: Product["key_facts"] }) {
  if (!facts?.length) return null;
  return (
    <ul aria-label="Key facts" className={"grid grid-cols-2 gap-x-3.5 gap-y-5 bg-surface px-5 py-6 wide:grid-cols-4 wide:gap-5 wide:px-7"}>
      {facts.slice(0, 4).map((fact, index) => {
        const Icon = factIcons[fact.icon] ?? icons.check;
        return (
          <li key={index} className="flex min-w-0 flex-col items-start gap-2 wide:flex-row wide:items-center wide:gap-3.5">
            <Icon size={24} strokeWidth={1.6} className={`size-[2.125rem] shrink-0 ${factColours[index]}`} aria-hidden="true" />
            <span className="min-w-0 leading-snug">
              <strong className="block font-semibold">{fact.title}</strong>
              {fact.note && <span className="text-sm text-muted-foreground">{fact.note}</span>}
            </span>
          </li>
        );
      })}
    </ul>
  );
}

/** Staff name the features themselves, so the icon follows the usual names. */
const featureIcons: [RegExp, LucideIcon | undefined][] = [
  [/heat|temperature/i, factIcons.heat], [/speed|fast/i, factIcons.speed], [/diameter|size|dimension/i, factIcons.size],
  [/spool|weight|pack/i, factIcons.weight], [/finish|surface|colour/i, factIcons.finish], [/flex|hardness/i, factIcons.flex],
];

/** The features that staff wrote for this product, side by side. "Name: detail" gets its name in bold. */
export function KeyFeatures({ lines }: { lines: string[] }) {
  return (
    <section aria-label="Key features">
      <ul className="flex flex-wrap gap-px bg-border">
        {lines.map((line) => {
          const [, name, detail] = /^([^:]{2,40}):\s+(.+)$/.exec(line) ?? [];
          const Icon = featureIcons.find(([words]) => name && words.test(name))?.[1] ?? icons.check;
          return (
            <li key={line} className="min-w-0 flex-[1_0_calc(50%-1px)] bg-surface px-4 py-5 leading-normal [overflow-wrap:anywhere] wide:basis-[calc(25%-1px)] wide:px-7 wide:py-6">
              <Icon size={24} className="mb-2.5 text-primary" aria-hidden="true" />
              {name ? (
                <>
                  <strong className="block font-display text-lg font-semibold leading-snug">{name}</strong>{" "}
                  <span className="text-muted-foreground">{detail[0].toUpperCase() + detail.slice(1)}</span>
                </>
              ) : line}
            </li>
          );
        })}
      </ul>
    </section>
  );
}

/** What works on which printer, and what needs care. */
export function PrinterFit({ lines }: { lines: NonNullable<Product["printer_fit"]> }) {
  return (
    <section aria-labelledby="printer-fit-title" className="px-5 py-6 wide:px-7">
      <h3 id="printer-fit-title" className={`${panelTitle} mb-[1.125rem]`}>Will it work on your printer?</h3>
      <ul className="grid gap-x-10 gap-y-3.5 wide:grid-cols-2">
        {lines.map((line, index) => {
          const warns = line.kind === "warning";
          const Icon = warns ? icons.warning : icons.check;
          return (
            <li key={index} className="flex gap-3">
              <Icon size={20} strokeWidth={2.2} className={`mt-0.5 shrink-0 ${warns ? "text-warning" : "text-success"}`} aria-hidden="true" />
              <span className="min-w-0 leading-[1.4]">
                <strong className="block font-semibold"><span className="sr-only">{warns ? "Take care: " : "Works: "}</span>{line.title}</strong>
                {line.note && <span className="text-[0.9375rem] text-muted-foreground">{line.note}</span>}
              </span>
            </li>
          );
        })}
      </ul>
    </section>
  );
}
