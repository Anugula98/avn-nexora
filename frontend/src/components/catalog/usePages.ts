import { useState } from "react";

interface Page<Row> { page: number; pages: number; results: Row[] }

/** The first page comes with the product page; "Show more" adds the next ones below it. */
export function usePages<Row extends { id: number }>(first: Page<Row> | null, load: (page: number) => Promise<Page<Row>>) {
  const [added, setAdded] = useState<Row[]>([]);
  const [last, setLast] = useState(1);
  const [state, setState] = useState<"ready" | "busy" | "failed">("ready");

  async function more() {
    setState("busy");
    try {
      const next = await load(last + 1);
      setAdded((rows) => [...rows, ...next.results]);
      setLast(next.page);
      setState("ready");
    } catch {
      setState("failed");
    }
  }

  // A row published meanwhile pushes the others down a page, so one can come twice.
  const rows = [...new Map([...(first?.results ?? []), ...added].map((row) => [row.id, row])).values()];
  return { rows, hasMore: last < (first?.pages ?? 1), more, state };
}
