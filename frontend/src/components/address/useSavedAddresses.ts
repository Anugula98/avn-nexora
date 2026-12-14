"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { ApiError } from "@/services/api";
import { listAddresses, type Address } from "@/services/auth";

export const DELIVERY_FIELDS = [
  "recipient_name", "phone", "line1", "line2", "city", "state", "pin_code",
] as const;
export type DeliveryAddress = Pick<Address, (typeof DELIVERY_FIELDS)[number]>;

export function deliveryAddress(address: Address): DeliveryAddress {
  return Object.fromEntries(DELIVERY_FIELDS.map((name) => [name, address[name]])) as DeliveryAddress;
}

/** The saved address the form currently shows, if its values were not edited. */
export function findSaved(saved: Address[], current: DeliveryAddress): Address | undefined {
  return saved.find((address) => DELIVERY_FIELDS.every((name) => address[name] === current[name].trim()));
}

/**
 * The customer's saved addresses. They reload when the customer comes back to this tab, so an
 * address added on another tab or device appears without a page reload.
 */
export function useSavedAddresses(enabled: boolean, onFirstLoad?: (addresses: Address[]) => void) {
  const [addresses, setAddresses] = useState<Address[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const firstLoad = useRef(onFirstLoad);
  const request = useRef(0);

  const refresh = useCallback(async () => {
    const current = ++request.current;
    try {
      const rows = await listAddresses();
      if (current !== request.current) return; // a newer reload is on its way
      setAddresses(rows);
      setError(null);
      firstLoad.current?.(rows);
      firstLoad.current = undefined;
    } catch (err) {
      if (current !== request.current) return;
      setError(err instanceof ApiError ? err.message : "Could not load your saved addresses.");
    }
  }, []);

  useEffect(() => {
    if (!enabled) return;
    const reload = () => { if (document.visibilityState === "visible") void refresh(); };
    const first = setTimeout(refresh);
    window.addEventListener("focus", reload);
    document.addEventListener("visibilitychange", reload);
    return () => {
      clearTimeout(first);
      request.current += 1;
      window.removeEventListener("focus", reload);
      document.removeEventListener("visibilitychange", reload);
    };
  }, [enabled, refresh]);

  return { addresses, error, refresh };
}
