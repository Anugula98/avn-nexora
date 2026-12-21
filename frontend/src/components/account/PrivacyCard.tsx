"use client";

import { useState, type FormEvent } from "react";
import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Card, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Field } from "@/components/ui/field";
import { Input } from "@/components/ui/input";
import { downloadBlob } from "@/lib/download";
import { ApiError } from "@/services/api";
import { deleteMyAccount, exportMyData } from "@/services/auth";

/** Download or delete the personal data of an account. Staff accounts are closed by an admin. */
export function PrivacyCard({ canDelete, onDeleted }: { canDelete: boolean; onDeleted: () => void }) {
  const [busy, setBusy] = useState(false);
  const [asking, setAsking] = useState(false);
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);

  async function run(work: () => Promise<void>, failure: string) {
    setBusy(true);
    setError(null);
    try {
      await work();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : failure);
    } finally {
      setBusy(false);
    }
  }

  const download = () => run(async () => {
    const data = await exportMyData();
    downloadBlob(new Blob([JSON.stringify(data, null, 2)], { type: "application/json" }), "avn-nexora-my-data.json");
  }, "Your data could not be downloaded.");

  function remove(event: FormEvent) {
    event.preventDefault();
    void run(async () => {
      await deleteMyAccount(password);
      onDeleted();
    }, "Your account could not be deleted.");
  }

  return (
    <Card>
      <CardHeader>
        <CardTitle>Your data</CardTitle>
        <CardDescription>Download what we hold about you{canDelete ? ", or delete your account" : ""}.</CardDescription>
      </CardHeader>
      <div className="space-y-4">
        {error && <Alert>{error}</Alert>}
        <div className="flex flex-wrap gap-3">
          <Button type="button" variant="outline" disabled={busy} onClick={download}>Download my data</Button>
          {canDelete && !asking && (
            <Button type="button" variant="destructive" disabled={busy} onClick={() => setAsking(true)}>Delete my account</Button>
          )}
        </div>
        {asking && (
          <form onSubmit={remove} className="space-y-4">
            <p>
              This cannot be undone. Your name, email, phone number, saved addresses and wishlist are erased from your
              account and you can no longer sign in. We keep your orders and invoices, because the law requires it.
              Quotations, support messages and uploaded 3D files are not erased by this step.
            </p>
            <Field label="Your password">
              <Input id="delete_password" type="password" autoComplete="current-password" required value={password} onChange={(e) => setPassword(e.target.value)} />
            </Field>
            <div className="flex flex-wrap gap-3">
              <Button type="submit" variant="destructive" disabled={busy}>Delete for ever</Button>
              <Button type="button" variant="outline" disabled={busy} onClick={() => { setAsking(false); setPassword(""); setError(null); }}>Keep my account</Button>
            </div>
          </form>
        )}
      </div>
    </Card>
  );
}
