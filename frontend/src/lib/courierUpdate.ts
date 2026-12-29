import { statusLabel } from "@/components/ui/badge";

/** Courier words that a customer would not understand. */
const PLAIN_WORDS: Record<string, string> = {
  manifested: "Parcel registered with the courier",
  not_picked: "Waiting for the courier to collect it",
  dispatched: "Out for delivery",
  rto: "Going back to us",
  returned_to_origin: "Returned to us",
};

type CourierEvent = { courier_status: string; location: string; description: string };

/** What the page shows for one update of the courier. */
export function courierUpdate({ courier_status, location, description }: CourierEvent): { title: string; detail: string } {
  if (courier_status.startsWith("return_to_origin")) return { title: "Going back to us", detail: location };
  if (courier_status.toLowerCase().startsWith("undelivered")) return { title: "The courier could not deliver it", detail: description || location };
  const words = PLAIN_WORDS[courier_status.toLowerCase()];
  // The courier's own description of these uses the same jargon.
  return words ? { title: words, detail: location } : { title: statusLabel(courier_status), detail: description || location };
}
