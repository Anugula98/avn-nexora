/**
 * Whether ordering is paused for this visitor (Django admin, Feature flags, `ordering_paused`).
 * The API says so with the cart badges, which the header asks for on every page. The API also refuses
 * the order itself; this only keeps the shop from offering what would fail.
 */
let paused = false;
const listeners = new Set<() => void>();

export const ORDERING_PAUSED_MESSAGE = "Ordering is paused for now. You can look around and fill your cart. Please come back soon.";

export function setOrderingPaused(next: boolean) {
  if (next === paused) return;
  paused = next;
  listeners.forEach((listener) => listener());
}

export const isOrderingPaused = () => paused;

export function onOrderingPausedChange(listener: () => void) {
  listeners.add(listener);
  return () => { listeners.delete(listener); };
}
