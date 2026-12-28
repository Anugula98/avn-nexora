import { useSyncExternalStore } from "react";
import { isOrderingPaused, onOrderingPausedChange } from "@/lib/ordering";

/** False until the shop has answered. */
export function useOrderingPaused(): boolean {
  return useSyncExternalStore(onOrderingPausedChange, isOrderingPaused, () => false);
}
