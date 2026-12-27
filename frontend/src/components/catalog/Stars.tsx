import { icons } from "@/components/ui/icons";
import { cn } from "@/lib/utils";

const FIVE = [1, 2, 3, 4, 5];

export const reviewCount = (count: number) => `${count} ${count === 1 ? "review" : "reviews"}`;

/** Five stars, filled up to `value`; 4.3 fills a third of the last one. */
export function Stars({ value, className }: { value: number; className?: string }) {
  const row = (filled: boolean) => FIVE.map((star) => (
    <icons.rating key={star} size={20} fill={filled ? "currentColor" : "none"} className="shrink-0" aria-hidden="true" />
  ));
  return (
    <span role="img" aria-label={`${value} out of 5 stars`} className={cn("relative inline-flex shrink-0 text-warning", className)}>
      <span className="flex">{row(false)}</span>
      <span className="absolute inset-y-0 left-0 flex overflow-hidden" style={{ width: `${(value / 5) * 100}%` }}>{row(true)}</span>
    </span>
  );
}
