import type { LucideIcon } from "@/components/ui/icons";
import { cn } from "@/lib/utils";

/** One of several choices as a card. The whole card is the click area. */
export function Choice({ name, title, text, icon: Icon, checked, onPick }: {
  name: string;
  title: string;
  text: string;
  icon?: LucideIcon;
  checked: boolean;
  onPick: () => void;
}) {
  return (
    <label className={cn("flex cursor-pointer items-start gap-3 rounded-xl border-2 p-4", checked ? "border-primary bg-selected" : "border-input")}>
      <input type="radio" name={name} checked={checked} onChange={onPick} className="mt-0.5 size-5 shrink-0 accent-primary dark:[color-scheme:dark]" />
      <span className="min-w-0 flex-1">
        <span className="block break-words font-semibold">{title}</span>
        <span className="block break-words text-sm text-muted-foreground">{text}</span>
      </span>
      {Icon && <Icon size={24} className="shrink-0 text-primary" aria-hidden="true" />}
    </label>
  );
}
