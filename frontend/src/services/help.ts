import { getServerApiBase } from "./catalog";
import type { HelpArticle } from "./responses";

async function read<T>(path: string): Promise<T | null> {
  try {
    const response = await fetch(`${getServerApiBase()}${path}`, { signal: AbortSignal.timeout(3500), next: { revalidate: 30 } });
    return response.ok ? await response.json() as T : null;
  } catch {
    return null;
  }
}

/** The published questions and answers, in the order set in Wagtail. Empty when there are none. */
export const getHelpAnswers = async () => (await read<HelpArticle[]>("/support/kb/")) ?? [];

export interface SpoolPrices {
  /** Such as "PLA+". */
  label: string;
  spool_size: string;
  rows: { spools: number; price_inr: string; each_inr: string; saving_inr: string; name: string; slug: string; in_stock?: boolean }[];
}

/** Today's price of one spool and of each pack, or null when the shop sells no such packs. */
export async function getSpoolPrices(): Promise<SpoolPrices | null> {
  const prices = await read<Partial<SpoolPrices>>("/catalog/spool-prices/");
  return prices?.rows?.length ? prices as SpoolPrices : null;
}
