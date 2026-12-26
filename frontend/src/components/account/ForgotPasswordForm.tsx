"use client";

import { useState, type FormEvent } from "react";
import Link from "next/link";
import { Button, buttonVariants } from "@/components/ui/button";
import { Field } from "@/components/ui/field";
import { Input } from "@/components/ui/input";
import { useHydrated } from "@/hooks/useHydrated";
import { authMessage, checks, useFormErrors } from "@/lib/authForm";
import { requestPasswordReset } from "@/services/auth";
import { AuthTitle } from "./AuthFrame";
import { FormMessage } from "./FormMessage";

export function ForgotPasswordForm() {
  const hydrated = useHydrated();
  const [email, setEmail] = useState("");
  const [sentTo, setSentTo] = useState("");
  const [busy, setBusy] = useState(false);
  const { form, fields, message, setErrors } = useFormErrors();

  async function handleSubmit(event: FormEvent) {
    event.preventDefault();
    const wrong = { email: checks.email(email) };
    setErrors(wrong);
    if (wrong.email) return;
    setBusy(true);
    try {
      await requestPasswordReset(email.trim());
      setSentTo(email.trim());
    } catch (error) {
      setErrors({}, authMessage(error, "Could not send the link. Try again."));
    } finally {
      setBusy(false);
    }
  }

  if (sentTo) {
    // The same words whether or not the address has an account.
    return (
      <div className="grid gap-5">
        <div role="status">
          <AuthTitle title="Check your email" text={<>If an account uses <strong className="break-all text-foreground">{sentTo}</strong>, a reset link is on its way. Look in your spam folder too.</>} />
        </div>
        <Link href="/login" className={buttonVariants({ size: "lg", variant: "outline" })}>Back to sign in</Link>
        <Link href="/reset-password" className="pg-link inline-flex min-h-11 items-center justify-self-start">Enter the code by hand</Link>
      </div>
    );
  }
  return (
    <>
      <form ref={form} onSubmit={handleSubmit} noValidate className="grid gap-4">
        <AuthTitle title="Reset your password" text="Enter your email. We’ll send you a link to choose a new password." />
        <FormMessage>{message}</FormMessage>
        <Field label="Email" error={fields.email}>
          <Input type="email" autoComplete="email" value={email} onChange={(e) => setEmail(e.target.value)} placeholder="you@example.com" />
        </Field>
        <Button type="submit" size="lg" variant="cart" disabled={!hydrated} loading={busy}>{busy ? "Sending…" : "Send reset link"}</Button>
      </form>
      <Link href="/login" className="pg-link inline-flex min-h-11 items-center justify-self-start">Back to sign in</Link>
    </>
  );
}
