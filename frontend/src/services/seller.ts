import { apiUrl } from "@/services/api";
import { getServerApiBase } from "@/services/catalog";
import type { components } from "@/services/generated/schema";

export type SellerInformation = components["schemas"]["SellerInformation"];

/** Who sells, or null when the shop does not answer. */
export async function getSellerInformation(): Promise<SellerInformation | null> {
  try {
    const res = await fetch(apiUrl(getServerApiBase(), "/cms/seller/"), {
      signal: AbortSignal.timeout(3500),
      cache: "no-store",
    });
    return res.ok ? ((await res.json()) as SellerInformation) : null;
  } catch {
    return null;
  }
}
