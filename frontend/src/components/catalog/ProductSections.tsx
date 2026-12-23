import { factIcons, icons } from "@/components/ui/icons";
import type { Product } from "@/services/catalog";

export const panelClass = "rounded-lg border border-border bg-surface";
export const panelTitle = "text-2xl font-bold leading-tight tracking-[-0.02em]";

const factColours = [
  "text-[#0b7f99] dark:text-[#22d3f5]", "text-[#1f5fc4] dark:text-[#6fa8ff]",
  "text-[#5140c9] dark:text-[#9f8cff]", "text-[#8a35d0] dark:text-[#c58bff]",
];

/** Up to four short facts with icons. */
export function KeyFacts({ facts }: { facts: Product["key_facts"] }) {
  if (!facts?.length) return null;
  return (
    <ul aria-label="Key facts" className={`${panelClass} mt-10 grid grid-cols-2 gap-x-3.5 gap-y-5 px-7 py-6 wide:grid-cols-4 wide:gap-5`}>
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

/** The features that staff wrote for this product. "Name: detail" gets its name in bold. */
export function KeyFeatures({ lines }: { lines: string[] }) {
  return (
    <section id="key-features" aria-labelledby="key-features-title" className={`${panelClass} mt-5 scroll-mt-6 px-7 py-[1.625rem]`}>
      <h2 id="key-features-title" className={`${panelTitle} mb-[1.125rem]`}>Key features</h2>
      <ul className={lines.length > 3 ? "gap-x-10 wide:columns-2" : undefined}>
        {lines.map((line) => {
          const [, name, detail] = /^([^:]{2,40}):\s+(.+)$/.exec(line) ?? [];
          return (
            <li key={line} className="flex break-inside-avoid gap-3 pb-3 leading-normal">
              <icons.check size={20} strokeWidth={2.2} className="mt-0.5 shrink-0 text-success" aria-hidden="true" />
              <span className="min-w-0 [overflow-wrap:anywhere]">
                {name ? <><strong className="font-semibold">{name}:</strong> <span className="text-muted-foreground">{detail}</span></> : line}
              </span>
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
    <section id="printer-fit" aria-labelledby="printer-fit-title" className={`${panelClass} scroll-mt-6 px-[1.625rem] pb-[1.375rem] pt-[1.625rem]`}>
      <h2 id="printer-fit-title" className={`${panelTitle} mb-[1.125rem]`}>Will it work on your printer?</h2>
      <ul className="flex flex-col gap-3.5">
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

/** The shop has no reviews yet, so there is nothing to count and no button. */
export function Reviews() {
  return (
    <section id="reviews" aria-labelledby="reviews-title" className={`${panelClass} mt-5 scroll-mt-6 px-7 py-[1.625rem]`}>
      <h2 id="reviews-title" className={`${panelTitle} mb-1`}>Reviews</h2>
      <p className="text-muted-foreground">No reviews yet.</p>
    </section>
  );
}
