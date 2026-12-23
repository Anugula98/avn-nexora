import Link from "next/link";

export interface Crumb { label: string; href?: string }

/**
 * The last item is the current page and is not a link. With `parents`, every item is a page above
 * this one: use it where the page's own title follows at once.
 */
export function Breadcrumb({ items, parents = false }: { items: Crumb[]; parents?: boolean }) {
  return (
    <nav aria-label="Breadcrumb" className="text-sm text-muted-foreground">
      <ol className="flex flex-wrap items-center gap-x-2">
        {items.map((item, index) => {
          const end = index === items.length - 1;
          const last = end && !parents;
          return (
            <li key={index} className="flex min-w-0 items-center gap-2">
              {item.href && !last
                ? <Link href={item.href} className="py-3 hover:text-primary hover:underline">{item.label}</Link>
                : <span aria-current={last ? "page" : undefined} className={last ? "py-3 font-medium text-foreground" : "py-3"}>{item.label}</span>}
              {!end && <span aria-hidden="true">›</span>}
            </li>
          );
        })}
      </ol>
    </nav>
  );
}
