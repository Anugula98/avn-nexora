import Link from "next/link";
import { buttonVariants } from "./button";
import { icons, type LucideIcon } from "./icons";

/** Page numbers to show: the first, the last, and the ones around the current page. Null is a gap. */
export function pageNumbers(page: number, pages: number): (number | null)[] {
  const shown = [...new Set([1, page - 1, page, page + 1, pages])].filter((n) => n >= 1 && n <= pages);
  return shown.flatMap((n, index) => {
    const gap = index ? n - shown[index - 1] : 1;
    return gap === 1 ? [n] : gap === 2 ? [n - 1, n] : [null, n];
  });
}

export function Pagination({ page, pages, href }: { page: number; pages: number; href: (page: number) => string }) {
  if (pages <= 1) return null;
  const step = (target: number, label: string, Icon: LucideIcon) =>
    target >= 1 && target <= pages && (
      <Link href={href(target)} aria-label={label} className={buttonVariants({ variant: "outline", size: "icon" })}>
        <Icon size={20} aria-hidden="true" />
      </Link>
    );
  return (
    <nav aria-label="Pages" className="flex flex-wrap items-center justify-center gap-2">
      {step(page - 1, "Previous page", icons.left)}
      {pageNumbers(page, pages).map((n, index) => n === null ? (
        <span key={`gap-${index}`} aria-hidden="true" className="px-1 text-muted-foreground">…</span>
      ) : (
        <Link
          key={n} href={href(n)} aria-label={`Page ${n}`} aria-current={n === page ? "page" : undefined}
          className={buttonVariants({ variant: n === page ? "default" : "outline", size: "icon" })}
        >
          {n}
        </Link>
      ))}
      {step(page + 1, "Next page", icons.right)}
    </nav>
  );
}
