import { useEffect, useState } from "react";
import { getCartBadges } from "@/services/catalog";

/** True or false once the shop has answered, until then undefined. A failed request stays undefined. */
export function useSignedIn(): boolean | undefined {
  const [signedIn, setSignedIn] = useState<boolean>();
  useEffect(() => {
    const controller = new AbortController();
    getCartBadges(controller.signal).then(
      (badges) => { if (!controller.signal.aborted) setSignedIn(badges.authenticated); },
      () => undefined,
    );
    return () => controller.abort();
  }, []);
  return signedIn;
}
