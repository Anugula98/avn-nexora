"use client";

import { useState } from "react";
import { Button } from "@/components/ui/button";
import { Field } from "@/components/ui/field";
import { Input } from "@/components/ui/input";

/** `applied` is the code in the total. `onApply` answers with the reason when a code does not work. */
export function CouponBox({ applied, code, onCode, onApply, checksLater }: {
  applied: string;
  code: string;
  onCode: (code: string) => void;
  onApply: (code: string) => Promise<string>;
  /** Before the address is known, a code can only be kept for the next step. */
  checksLater: boolean;
}) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [kept, setKept] = useState(false);

  async function send(wanted: string) {
    if (checksLater) return setKept(!!wanted.trim());
    setBusy(true);
    setError(await onApply(wanted.trim()));
    setBusy(false);
  }

  if (applied && !checksLater) {
    return (
      <div className="flex items-center justify-between gap-3 border-t border-border pt-3">
        <p role="status" className="min-w-0 break-words">Coupon <strong>{applied}</strong> is used.</p>
        <Button variant="ghost" size="sm" className="text-primary" loading={busy} onClick={() => { onCode(""); void send(""); }}>Remove<span className="sr-only"> coupon</span></Button>
      </div>
    );
  }
  return (
    <form className="border-t border-border pt-4" onSubmit={(event) => { event.preventDefault(); void send(code); }}>
      <div className="flex items-start gap-2.5">
        <Field
          label="Coupon code" className="flex-1" error={error}
          hint={kept && checksLater ? "We check the code on the next step." : undefined}
        >
          <Input id="chk-coupon" autoComplete="off" placeholder="If you have one" value={code} onChange={(event) => { onCode(event.target.value); setError(""); setKept(false); }} />
        </Field>
        <Button type="submit" variant="outline" loading={busy} className="mt-6">Apply</Button>
      </div>
    </form>
  );
}
