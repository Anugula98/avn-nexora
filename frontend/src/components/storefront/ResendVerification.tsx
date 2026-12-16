"use client";

import { useState } from "react";
import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Field } from "@/components/ui/field";
import { Input } from "@/components/ui/input";
import { ApiError } from "@/services/api";
import { resendVerification } from "@/services/auth";

/**
 * Asks for the verification email again. Without `email` the customer types the address.
 * Not a <form>: two of the pages show it inside theirs.
 */
export function ResendVerification({ email }: { email?: string }) {
  const [typed, setTyped] = useState("");
  const [sent, setSent] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  const address = (email ?? typed).trim();

  async function send() {
    setSent(null);
    setError(null);
    setLoading(true);
    try {
      setSent((await resendVerification(address)).detail);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "The email could not be sent.");
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="space-y-3 rounded-md bg-muted p-4 text-sm">
      <p>No email? Look in your spam folder first. The link in it works for 24 hours.</p>
      {email === undefined && (
        <Field label="Your email address">
          <Input type="email" autoComplete="email" value={typed} onChange={(e) => setTyped(e.target.value)} placeholder="you@example.com" />
        </Field>
      )}
      <Button type="button" variant="outline" onClick={send} loading={loading} disabled={!address}>
        {loading ? "Sending…" : "Send the email again"}
      </Button>
      {sent && <Alert tone="success">{sent}</Alert>}
      {error && <Alert>{error}</Alert>}
    </div>
  );
}
