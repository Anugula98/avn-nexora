import { useSyncExternalStore } from "react";

const noSubscribe = () => () => {};

/**
 * False in the server HTML and during hydration, true once React has attached on the client.
 * Use it to disable controls on pre-rendered pages: before hydration a click on them is lost
 * (a button does nothing, a form falls back to a plain submission that reloads the page).
 */
export function useHydrated(): boolean {
  return useSyncExternalStore(noSubscribe, () => true, () => false);
}
