import { useState, useSyncExternalStore } from "react";
import { canRun3D } from "@/lib/webgl";

const noSubscribe = () => () => {};

/** False on the server and during hydration, then whether this device gets 3D (checked once). */
export function useCanRun3D(wanted: boolean): boolean {
  const [check] = useState(() => {
    let result: boolean | undefined;
    return () => (result ??= canRun3D());
  });
  return useSyncExternalStore(noSubscribe, () => wanted && check(), () => false);
}
