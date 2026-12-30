import { icons } from "@/components/ui/icons";
import { cn } from "@/lib/utils";

const STEPS = ["Delivery", "Review", "Payment"];

export function Steps({ current }: { current: number }) {
  return (
    <ol aria-label="Checkout steps" className="flex max-w-[40rem] items-center gap-2 text-sm font-semibold sm:gap-3.5 sm:text-base">
      {STEPS.map((name, index) => (
        <li
          key={name} aria-current={index === current ? "step" : undefined}
          className={cn("flex items-center gap-2 sm:gap-2.5", index < STEPS.length - 1 && "flex-1", index > current && "text-muted-foreground")}
        >
          <span
            className={cn(
              "grid size-7 shrink-0 place-items-center rounded-full border-2 text-sm font-bold sm:size-8",
              index < current ? "border-success bg-success text-success-foreground"
                : index === current ? "border-primary bg-primary text-primary-foreground" : "border-input",
            )}
          >
            {index < current ? <icons.check size={16} strokeWidth={2.6} aria-label="Done" /> : index + 1}
          </span>
          {name}
          {index < STEPS.length - 1 && <span aria-hidden="true" className={cn("h-0.5 min-w-2 flex-1", index < current ? "bg-success" : "bg-border")} />}
        </li>
      ))}
    </ol>
  );
}
