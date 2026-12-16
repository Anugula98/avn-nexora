import type { CustomerOrder } from "@/services/responses";

/** How often an open order is read again. */
export const ORDER_POLL_MS = 10_000;

/** Nothing more happens to an order in these states without the customer acting. */
const FINISHED = ["cancelled", "refunded", "returned", "delivered"];
export const isFinished = (order: { status: string }) => FINISHED.includes(order.status);

export const canCancel = (order: { status: string }) => ["pending_payment", "paid", "processing"].includes(order.status);

/** The groups above the list of orders. */
export const orderGroups = [
  { name: "In progress", statuses: ["pending_payment", "paid", "processing", "shipped"] },
  { name: "Delivered", statuses: ["delivered"] },
  { name: "Cancelled", statuses: ["cancelled"] },
  { name: "Returns and refunds", statuses: ["return_requested", "returned", "refunded"] },
];

export interface OrderStep {
  label: string;
  /** When it happened. Empty for a step that is still to come, or when the API has no date for it. */
  at: string;
  state: "done" | "next" | "stopped";
}

const MAIN = [
  ["pending_payment", "Order placed"],
  ["paid", "Payment confirmed"],
  ["shipped", "Shipped"],
  ["delivered", "Delivered"],
] as const;
const AFTER = [
  ["return_requested", "Return requested"],
  ["returned", "Returned"],
  ["cancelled", "Cancelled"],
  ["refunded", "Refunded"],
] as const;

/** The way of an order, from its own history. An order that was cancelled shows no steps to come. */
export function orderSteps(order: Pick<CustomerOrder, "status" | "created_at" | "status_history">): OrderStep[] {
  const when = (status: string) => (status === "pending_payment" ? order.created_at
    : order.status_history.findLast((entry) => entry.to_status === status)?.created_at) ?? "";
  const current = order.status === "processing" ? "paid" : order.status; // work on a paid order
  const position = MAIN.findIndex(([status]) => status === current);

  if (position >= 0) {
    return MAIN.map(([status, label], index) => (index <= position
      ? { label, at: when(status), state: "done" }
      : { label, at: "", state: "next" }));
  }
  return [
    ...MAIN.filter(([status]) => status === "pending_payment" || when(status))
      .map(([status, label]): OrderStep => ({ label, at: when(status), state: "done" })),
    ...AFTER.filter(([status]) => status === order.status || when(status))
      .map(([status, label]): OrderStep => ({ label, at: when(status), state: status === "cancelled" ? "stopped" : "done" })),
  ];
}

export const countItems = (order: Pick<CustomerOrder, "lines">) => order.lines.reduce((sum, line) => sum + line.quantity, 0);
