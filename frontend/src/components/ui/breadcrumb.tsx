import Link from "next/link";

export interface Crumb { label: string; href?: string }

/** The last item is the current page and is not a link. */
export function Breadcrumb({ items }: { items: Crumb[] }) {
  return (
    <nav aria-label="Breadcrumb" className="text-sm text-muted-foreground">
      <ol className="flex flex-wrap items-center gap-x-2">
        {items.map((item, index) => {
          const last = index === items.length - 1;
          return (
            <li key={index} className="flex min-w-0 items-center gap-2">
              {item.href && !last
                ? <Link href={item.href} className="py-3 hover:text-primary hover:underline">{item.label}</Link>
                : <span aria-current={last ? "page" : undefined} className={last ? "py-3 font-medium text-foreground" : "py-3"}>{item.label}</span>}
              {!last && <span aria-hidden="true">/</span>}
            </li>
          );
        })}
      </ol>
    </nav>
  );
}
