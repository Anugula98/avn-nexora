"use client";

import { useState, type FormEvent } from "react";
import { Button } from "@/components/ui/button";
import { ApiError } from "@/services/api";
import { requestStockAlert } from "@/services/catalog";
import { useProductChoice } from "./ProductChoice";

/** In place of the buttons while the chosen variant is sold out. Give it the variant's id as `key`. */
export function NotifyMe() {
  const { selected, variants, name, preview, hydrated } = useProductChoice();
  const [email, setEmail] = useState("");
  const [state, setState] = useState<"asking" | "busy" | "done">("asking");
  const [error, setError] = useState<string | null>(null);
  if (!selected) return null;
  const what = selected.colour || variants.length > 1 ? name : "This product";

  async function ask(event: FormEvent) {
    event.preventDefault();
    setState("busy");
    setError(null);
    try {
      await requestStockAlert(selected!.id, email.trim());
      setState("done");
    } catch (problem) {
      setError(problem instanceof ApiError ? problem.message : "Your request was not saved. Try again.");
      setState("asking");
    }
  }

  return (
    <section id={preview ? undefined : "notify"} aria-label="Out of stock" className="scroll-mt-6 rounded-lg border border-border bg-surface p-6">
      <h2 aria-live="polite" className="mb-1.5 text-[1.375rem] font-bold leading-tight tracking-tight">{what} is out of stock</h2>
      {state !== "done" && (
        <>
          <p className="mb-4 text-muted-foreground">Leave your email and we’ll write to you once, when it’s back.</p>
          <form onSubmit={(event) => void ask(event)} className="flex flex-wrap gap-2.5">
            <input
              type="email" required maxLength={254} autoComplete="email" aria-label="Email address" placeholder="you@example.com"
              value={email} onChange={(event) => { setEmail(event.target.value); setError(null); }}
              className="h-[3.375rem] min-w-0 flex-[1_1_12.5rem] rounded-button border border-border bg-field px-4 placeholder:text-muted-foreground"
            />
            <Button type="submit" variant="cart" loading={state === "busy"} disabled={!hydrated} className="h-[3.375rem] flex-[1_0_auto] px-7 text-base">
              Notify me
            </Button>
          </form>
        </>
      )}
      <p role="status" className="font-semibold text-success">
        {state === "done" && `Done. We’ll email you when ${what === "This product" ? "it" : what} is back.`}
      </p>
      {error && <p role="alert" className="mt-3 text-[0.9375rem] text-danger">{error}</p>}
    </section>
  );
}
