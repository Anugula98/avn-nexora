import { icons } from "@/components/ui/icons";
import { formatDateTime } from "@/lib/date";
import type { Step } from "@/lib/accountRecords";
import { cn } from "@/lib/utils";

/** The way of an order, quotation or return: side by side on a wide screen, below each other on a phone. */
export function ProgressSteps({ label: name, steps }: { label: string; steps: Step[] }) {
  const last = steps.findLastIndex((step) => step.state !== "next");
  return (
    <ol aria-label={name} className="flex flex-col sm:flex-row">
      {steps.map(({ label, at, state }, index) => {
        const Mark = state === "stopped" ? icons.close : icons.check;
        const following = steps[index + 1];
        return (
          <li key={label} aria-current={index === last ? "step" : undefined} className="relative flex flex-1 gap-4 pb-8 last:pb-0 sm:flex-col sm:items-center sm:gap-3 sm:pb-0 sm:text-center">
            {following && (
              <span
                aria-hidden="true"
                className={cn(
                  "absolute left-[0.9375rem] top-8 h-[calc(100%-2rem)] border-l-2 sm:left-[calc(50%+1.25rem)] sm:top-[0.9375rem] sm:h-0 sm:w-[calc(100%-2.5rem)] sm:border-l-0 sm:border-t-2",
                  following.state === "next" ? "border-dashed border-input" : "border-success",
                )}
              />
            )}
            <span className={cn(
              "grid size-8 shrink-0 place-items-center rounded-full",
              state === "done" ? "bg-success text-success-foreground" : state === "stopped" ? "bg-danger text-danger-foreground" : "border-2 border-input",
            )}>
              {state !== "next" && <Mark size={16} aria-hidden="true" />}
            </span>
            <span className="min-w-0">
              <span className={cn("block font-semibold", state === "next" && "font-normal text-muted-foreground")}>
                {label}{state === "next" && <span className="sr-only"> (not yet)</span>}
              </span>
              {formatDateTime(at) && <time dateTime={at} className="block text-sm text-muted-foreground">{formatDateTime(at)}</time>}
            </span>
          </li>
        );
      })}
    </ol>
  );
}
