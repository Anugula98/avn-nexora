import type { QuoteRequestDto } from "@/services/quotations";
import type { CustomerOrder, CustomerReturn } from "@/services/responses";

/** How often the account pages read a record again that can still change. */
export const ACCOUNT_POLL_MS = 10_000;

/** Nothing more happens to an order in these states without the customer acting. */
const FINISHED = ["cancelled", "refunded", "returned", "delivered"];
export const isFinished = (order: { status: string }) => FINISHED.includes(order.status);

export const canCancel = (order: { status: string }) => ["pending_payment", "paid", "processing"].includes(order.status);

/** The shop has to act next, so the answer can arrive at any moment. */
export const isQuoteOpen = (quote: { status: string }) => ["submitted", "under_review", "revision_requested"].includes(quote.status);
export const isReturnOpen = (item: { status: string }) => !["refunded", "rejected"].includes(item.status);

export const orderGroups = [
  { name: "In progress", statuses: ["pending_payment", "paid", "processing", "shipped"] },
  { name: "Delivered", statuses: ["delivered"] },
  { name: "Cancelled", statuses: ["cancelled"] },
  { name: "Returns and refunds", statuses: ["return_requested", "returned", "refunded"] },
];
export const quoteGroups = [
  { name: "Waiting for a price", statuses: ["submitted", "under_review", "revision_requested"] },
  { name: "Price ready", statuses: ["quoted", "accepted"] },
  { name: "Paid", statuses: ["paid"] },
  { name: "Closed", statuses: ["expired", "rejected"] },
];
export const returnGroups = [
  { name: "In progress", statuses: ["requested", "approved", "received", "inspected"] },
  { name: "Refunded", statuses: ["refunded"] },
  { name: "Rejected", statuses: ["rejected"] },
];

export interface Step {
  label: string;
  /** When it happened. Empty for a step that is still to come, or when the API has no date for it. */
  at: string;
  state: "done" | "next" | "stopped";
}

type Way = readonly (readonly [status: string, label: string])[];
type History = { to_status: string; created_at: string }[];

/**
 * The steps of `main` with the ones up to `status` done. A record that left this way, such as a
 * cancelled order, shows the steps it made and then those of `after`, and none to come.
 */
function steps(main: Way, after: Way, status: string, started: string, history: History, stopped: string[]): Step[] {
  const when = (wanted: string) => (wanted === main[0][0] ? started
    : history.findLast((entry) => entry.to_status === wanted)?.created_at) ?? "";
  const position = main.findIndex(([name]) => name === status);
  if (position >= 0) {
    return main.map(([name, label], index) => (index <= position
      ? { label, at: when(name), state: "done" }
      : { label, at: "", state: "next" }));
  }
  return [
    ...main.filter(([name]) => when(name)).map(([name, label]): Step => ({ label, at: when(name), state: "done" })),
    ...after.filter(([name]) => name === status || when(name))
      .map(([name, label]): Step => ({ label, at: when(name), state: stopped.includes(name) ? "stopped" : "done" })),
  ];
}

export function orderSteps(order: Pick<CustomerOrder, "status" | "created_at" | "status_history">): Step[] {
  return steps(
    [["pending_payment", "Order placed"], ["paid", "Payment confirmed"], ["shipped", "Shipped"], ["delivered", "Delivered"]],
    [["return_requested", "Return requested"], ["returned", "Returned"], ["cancelled", "Cancelled"], ["refunded", "Refunded"]],
    order.status === "processing" ? "paid" : order.status, // work on a paid order
    order.created_at, order.status_history, ["cancelled"],
  );
}

export function quoteSteps(quote: Pick<QuoteRequestDto, "status" | "created_at" | "status_history">): Step[] {
  return steps(
    [["submitted", "Requested"], ["quoted", "Price ready"], ["accepted", "Accepted"], ["paid", "Paid"]],
    [["expired", "Expired"], ["rejected", "Rejected"]],
    isQuoteOpen(quote) ? "submitted" : quote.status, // a revision waits for a new price
    quote.created_at, quote.status_history, ["expired", "rejected"],
  );
}

/** The API has no dates for a return after its first day. */
export function returnSteps(item: Pick<CustomerReturn, "status" | "created_at">): Step[] {
  return steps(
    [["requested", "Requested"], ["approved", "Approved"], ["received", "Received"], ["refunded", "Refunded"]],
    [["rejected", "Rejected"]],
    item.status === "inspected" ? "received" : item.status,
    item.created_at, [], ["rejected"],
  );
}

export const countItems = (order: Pick<CustomerOrder, "lines">) => order.lines.reduce((sum, line) => sum + line.quantity, 0);

/** The list as the server has it, after any record made on this page while that list was on its way. */
export function withLatest<Item extends { id: string }>(shown: Item[], latest: Item[]): Item[] {
  return [...shown.filter((item) => !latest.some((listed) => listed.id === item.id)), ...latest];
}
