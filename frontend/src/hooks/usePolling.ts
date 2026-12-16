import { useEffect, useRef } from "react";

export const POLL_INTERVAL_MS = 30_000;

/**
 * Runs `refresh` every 30 seconds (or `interval`) while the browser tab is visible, and at once when the visitor
 * comes back to it. `immediate` adds a first run on mount. A failed refresh is ignored: the page keeps its last data until the next one.
 */
export function usePolling(
  refresh: (signal: AbortSignal) => Promise<void>,
  enabled = true,
  immediate = false,
  interval = POLL_INTERVAL_MS
): void {
  const latest = useRef(refresh);
  useEffect(() => {
    latest.current = refresh;
  });

  useEffect(() => {
    if (!enabled) return;
    const controller = new AbortController();
    let timer: ReturnType<typeof setTimeout> | undefined;
    let running = false;

    const schedule = () => {
      clearTimeout(timer);
      if (!document.hidden && !controller.signal.aborted) timer = setTimeout(poll, interval);
    };
    // The next wait starts after the answer, so a slow server never gets overlapping requests.
    const poll = async () => {
      if (running) return;
      running = true;
      try {
        await latest.current(controller.signal);
      } catch {
        // Offline, or the server is busy.
      }
      running = false;
      schedule();
    };
    const onVisibility = () => {
      clearTimeout(timer);
      if (!document.hidden) void poll();
    };

    if (immediate && !document.hidden) void poll();
    else schedule();
    document.addEventListener("visibilitychange", onVisibility);
    return () => {
      controller.abort();
      clearTimeout(timer);
      document.removeEventListener("visibilitychange", onVisibility);
    };
  }, [enabled, immediate, interval]);
}
