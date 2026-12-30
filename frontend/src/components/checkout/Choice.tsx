import type { ReactNode } from "react";
import type { LucideIcon } from "@/components/ui/icons";
import { cn } from "@/lib/utils";

/** One of several choices as a card. The whole card is the click area. */
export function Choice({ name, title, text, icon: Icon, checked, onPick, action }: {
  name: string;
  title: string;
  text: string;
  icon?: LucideIcon;
  checked: boolean;
  onPick: () => void;
  /** A button beside the choice, such as Edit. */
  action?: ReactNode;
}) {
  return (
    <div className={cn("flex items-start rounded-xl border-2", checked ? "border-primary bg-selected" : "border-input")}>
      <label className="flex min-w-0 flex-1 cursor-pointer items-start gap-3 self-stretch p-4">
        <input type="radio" name={name} checked={checked} onChange={onPick} className="mt-0.5 size-5 shrink-0 accent-primary dark:[color-scheme:dark]" />
        <span className="min-w-0 flex-1">
          <span className="block break-words font-semibold">{title}</span>
          <span className="block break-words text-sm text-muted-foreground">{text}</span>
        </span>
        {Icon && <Icon size={24} className="shrink-0 text-primary" aria-hidden="true" />}
      </label>
      {action}
    </div>
  );
}
