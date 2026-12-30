import { icons } from "@/components/ui/icons";
import { orderSteps } from "@/lib/accountRecords";
import { formatDate, formatDateTime } from "@/lib/date";
import { cn } from "@/lib/utils";
import type { CustomerOrder } from "@/services/responses";

type Order = Pick<CustomerOrder, "status" | "created_at" | "status_history" | "expected_delivery_date">;

/** The way of an order that is not cancelled or sent back. */
const STAGES = ["pending_payment", "paid", "processing", "shipped", "delivered"];

/** Only these orders are still to be delivered; a cancelled or returned one has no delivery date. */
export const isOnItsWay = (order: { status: string }) => STAGES.slice(0, -1).includes(order.status);

/** Five-stage customer stepper mapped cleanly from backend order statuses. */
interface StepNode {
  label: string;
  at: string;
  expected?: string;
  subtext?: string;
  state: "done" | "current" | "upcoming" | "stopped";
}

function buildOrderStepper(order: Order): StepNode[] {
  const when = (status: string) =>
    status === "pending_payment"
      ? order.created_at
      : order.status_history.findLast((e) => e.to_status === status)?.created_at ?? "";

  const shortExpected = order.expected_delivery_date ? formatDate(order.expected_delivery_date) : "";

  // Cancelled, returned or refunded: the steps it made, and none to come.
  if (!STAGES.includes(order.status)) {
    return orderSteps(order).map(({ label, at, state }) => ({ label, at, state: state === "next" ? "upcoming" : state }));
  }

  const currentIdx = STAGES.indexOf(order.status);

  const defs = [
    { key: "pending_payment", label: "Order placed", subtext: "Order received" },
    { key: "paid", label: "Payment confirmed", subtext: "Payment verified" },
    { key: "processing", label: "Packed & Processed", subtext: "Ready for courier" },
    { key: "shipped", label: "Shipped", subtext: "In transit" },
    { key: "delivered", label: "Delivered", subtext: "Delivered" },
  ];

  return defs.map((def, i) => {
    const at = when(def.key);
    if (i < currentIdx || (order.status === "delivered" && i === currentIdx)) {
      return { label: def.label, at, state: "done" };
    }
    if (i === currentIdx) {
      return { label: def.label, at: at || order.created_at, subtext: def.subtext, state: "current" };
    }
    return {
      label: def.label,
      at: "",
      expected: def.key === "delivered" && shortExpected ? `Expected: ${shortExpected}` : undefined,
      state: "upcoming",
    };
  });
}

/** How far an order is. The order page and the page after paying both show this. */
export function OrderProgress({ order }: { order: Order }) {
  const stepper = buildOrderStepper(order);
  return (
    <ol aria-label="Order progress" className="flex flex-col gap-6 sm:flex-row sm:gap-0">
      {stepper.map((step, index) => {
        const next = stepper[index + 1];
        const lineDone = next && next.state !== "upcoming";
        return (
          <li
            key={step.label}
            aria-current={step.state === "current" ? "step" : undefined}
            className="relative flex flex-1 gap-4 sm:flex-col sm:items-center sm:gap-2.5 sm:text-center"
          >
            {next && (
              <span
                aria-hidden="true"
                className={cn(
                  "absolute left-[0.9375rem] top-8 h-[calc(100%-0.5rem)] border-l-2 sm:left-[calc(50%+1.25rem)] sm:top-[0.9375rem] sm:h-0 sm:w-[calc(100%-2.5rem)] sm:border-l-0 sm:border-t-2",
                  lineDone ? "border-emerald-500" : "border-dashed border-input dark:border-slate-700",
                )}
              />
            )}
            <span
              className={cn(
                "relative z-10 grid size-8 shrink-0 place-items-center rounded-full",
                step.state === "done" && "bg-emerald-500 text-slate-950",
                step.state === "current" && "border-2 border-teal-400 bg-teal-500/20 ring-4 ring-teal-500/25 shadow-[0_0_16px_rgba(20,184,166,0.5)] motion-safe:animate-pulse",
                step.state === "stopped" && "bg-rose-500 text-white",
                step.state === "upcoming" && "border-2 border-dashed border-input dark:border-slate-600 dark:bg-[#0B111A]",
              )}
            >
              {step.state === "done" && <icons.check size={16} aria-hidden="true" />}
              {step.state === "stopped" && <icons.close size={16} aria-hidden="true" />}
              {step.state === "current" && <span className="size-2.5 rounded-full bg-teal-400" />}
            </span>
            <div className="min-w-0">
              <p className={cn(
                "text-xs sm:text-sm",
                step.state === "current" ? "font-bold text-foreground dark:text-white" : step.state === "done" ? "font-semibold text-foreground dark:text-slate-200" : "text-muted-foreground dark:text-slate-400",
              )}>
                {step.label}
              </p>
              {formatDateTime(step.at) && (
                <time dateTime={step.at} className="block text-xs text-muted-foreground dark:text-slate-400">{formatDateTime(step.at)}</time>
              )}
              {step.subtext && <p className="text-xs font-medium text-teal-800 dark:text-teal-400">{step.subtext}</p>}
              {step.expected && <p className="text-xs text-muted-foreground dark:text-slate-400">{step.expected}</p>}
            </div>
          </li>
        );
      })}
    </ol>
  );
}
