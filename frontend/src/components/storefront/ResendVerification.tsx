"use client";

import React, { useId, useState } from "react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { ApiError } from "@/services/api";
import { resendVerification } from "@/services/auth";

/**
 * Asks for the verification email again. Without `email` the customer types the address.
 * Not a <form>: two of the pages show it inside theirs.
 */
export function ResendVerification({ email }: { email?: string }) {
  const id = useId();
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
    <div className="space-y-3 rounded-md border border-border p-3 text-sm">
      <p className="text-muted-foreground">
        No email? Look in your spam folder first. The link in it works for 24 hours.
      </p>
      {email === undefined && (
        <div>
          <Label htmlFor={id}>Your email address</Label>
          <Input
            id={id}
            type="email"
            autoComplete="email"
            value={typed}
            onChange={(e) => setTyped(e.target.value)}
            placeholder="you@example.com"
          />
        </div>
      )}
      <Button type="button" variant="outline" onClick={send} disabled={loading || !address}>
        {loading ? "Sending..." : "Send the email again"}
      </Button>
      {sent && (
        <p role="status" className="text-foreground">
          {sent}
        </p>
      )}
      {error && (
        <p role="alert" className="text-red-700 dark:text-red-300">
          {error}
        </p>
      )}
    </div>
  );
}
