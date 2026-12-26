"use client";

import { useState, type FormEvent } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { ResendVerification } from "@/components/storefront/ResendVerification";
import { Button } from "@/components/ui/button";
import { Field } from "@/components/ui/field";
import { Input } from "@/components/ui/input";
import { useHydrated } from "@/hooks/useHydrated";
import { authMessage, checks, useFormErrors } from "@/lib/authForm";
import { signInHref } from "@/lib/safeNext";
import { ApiError } from "@/services/api";
import { loginUser } from "@/services/auth";
import { AuthTitle } from "./AuthFrame";
import { FormMessage } from "./FormMessage";
import { PasswordInput } from "./PasswordInput";

/** `next` is a page of this site, already checked by safeNext. */
export function SignInForm({ next }: { next: string }) {
  const router = useRouter();
  const hydrated = useHydrated(); // before this, the browser would send the form itself
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [code, setCode] = useState("");
  const [needsCode, setNeedsCode] = useState(false);
  const [unverified, setUnverified] = useState("");
  const [busy, setBusy] = useState(false);
  const { form, fields, message, setErrors } = useFormErrors();

  async function handleSubmit(event: FormEvent) {
    event.preventDefault();
    const wrong = needsCode ? { code: checks.code(code) }
      : { email: checks.email(email), password: password ? "" : "Enter your password." };
    setUnverified("");
    setErrors(wrong);
    if (Object.values(wrong).some(Boolean)) return;
    setBusy(true);
    try {
      await loginUser({ email: email.trim(), password, totp_code: needsCode ? code.replace(/\s/g, "") : "" });
      router.push(next); // the button stays busy until the next page is there
      return;
    } catch (error) {
      const reason = error instanceof ApiError ? error.details?.code : undefined;
      if (reason === "mfa_required") {
        setNeedsCode(true);
        setCode("");
      } else if (reason === "mfa_invalid") {
        setErrors({ code: "That code is not right. Type the newest one from your app." });
      } else if (error instanceof ApiError && error.status === 400 && !reason) {
        // The email stays in its box. The password is typed again.
        setNeedsCode(false);
        setPassword("");
        setErrors({}, "Email or password is not right.");
      } else {
        if (reason === "email_not_verified") setUnverified(email.trim());
        setErrors({}, authMessage(error, "Could not sign you in. Try again."));
      }
    }
    setBusy(false);
  }

  if (needsCode) {
    return (
      <>
        <form ref={form} onSubmit={handleSubmit} noValidate className="grid gap-4">
          <AuthTitle title="Enter your code" text="Open your authenticator app and type the 6-digit code for AVN Nexora." />
          <FormMessage>{message}</FormMessage>
          <Field label="6-digit code" error={fields.code}>
            <Input autoFocus inputMode="numeric" autoComplete="one-time-code" maxLength={7} value={code} onChange={(e) => setCode(e.target.value)} placeholder="123456" />
          </Field>
          <Button type="submit" size="lg" variant="cart" loading={busy}>{busy ? "Checking…" : "Verify and sign in"}</Button>
        </form>
        <button type="button" className="pg-link min-h-11 justify-self-start" onClick={() => { setNeedsCode(false); setPassword(""); setErrors({}); }}>Back to sign in</button>
      </>
    );
  }
  return (
    <>
      <form ref={form} onSubmit={handleSubmit} noValidate className="grid gap-4">
        <AuthTitle title="Sign in" text="See your orders, quotations and saved addresses." />
        <FormMessage>{message}</FormMessage>
        {unverified && <ResendVerification email={unverified} />}
        <Field label="Email" error={fields.email}>
          <Input type="email" autoComplete="email" value={email} onChange={(e) => setEmail(e.target.value)} placeholder="you@example.com" />
        </Field>
        <Field label="Password" error={fields.password}>
          <PasswordInput autoComplete="current-password" value={password} onChange={(e) => setPassword(e.target.value)} />
        </Field>
        <Link href="/forgot-password" className="pg-link inline-flex min-h-11 items-center justify-self-start">Forgot password?</Link>
        <Button type="submit" size="lg" variant="cart" disabled={!hydrated} loading={busy}>{busy ? "Signing in…" : "Sign in"}</Button>
      </form>
      <p className="text-muted-foreground">New here? <Link href={signInHref(next === "/account" ? null : next, "/register")} className="pg-link inline-flex min-h-11 items-center">Create an account</Link></p>
    </>
  );
}
