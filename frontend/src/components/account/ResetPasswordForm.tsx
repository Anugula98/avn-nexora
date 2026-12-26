"use client";

import { useState, type FormEvent } from "react";
import Link from "next/link";
import { Button, buttonVariants } from "@/components/ui/button";
import { Field } from "@/components/ui/field";
import { Input } from "@/components/ui/input";
import { useHydrated } from "@/hooks/useHydrated";
import { authMessage, checks, fieldErrors, useFormErrors } from "@/lib/authForm";
import { confirmPasswordReset } from "@/services/auth";
import { AuthTitle } from "./AuthFrame";
import { FormMessage } from "./FormMessage";
import { PasswordInput } from "./PasswordInput";

/** The link in the email carries `uid` and `token`. The boxes are only for someone who copies them by hand. */
export function ResetPasswordForm({ uid: linkUid, token: linkToken }: { uid: string; token: string }) {
  const fromLink = !!linkUid && !!linkToken;
  const hydrated = useHydrated();
  const [uid, setUid] = useState(linkUid);
  const [token, setToken] = useState(linkToken);
  const [password, setPassword] = useState("");
  const [done, setDone] = useState(false);
  const [busy, setBusy] = useState(false);
  const { form, fields, message, setErrors } = useFormErrors();

  async function handleSubmit(event: FormEvent) {
    event.preventDefault();
    const wrong = {
      uid: uid.trim() ? "" : "Enter the UID from the email.",
      token: token.trim() ? "" : "Enter the token from the email.",
      password: checks.newPassword(password),
    };
    setErrors(wrong);
    if (Object.values(wrong).some(Boolean)) return;
    setBusy(true);
    try {
      await confirmPasswordReset({ uid: uid.trim(), token: token.trim(), new_password: password });
      setPassword("");
      setDone(true);
    } catch (error) {
      const found = fieldErrors(error, { new_password: "password" });
      setErrors(found, Object.keys(found).length ? "" : authMessage(error, "Could not save the new password. Try again."));
    } finally {
      setBusy(false);
    }
  }

  if (done) {
    return (
      <div className="grid gap-5">
        <div role="status"><AuthTitle title="Your new password is saved" text="Use it the next time you sign in." /></div>
        <Link href="/login" className={buttonVariants({ size: "lg", variant: "cart" })}>Sign in</Link>
      </div>
    );
  }
  return (
    <>
      <form ref={form} onSubmit={handleSubmit} noValidate className="grid gap-4">
        <AuthTitle title="Choose a new password" text="It replaces the old password of your account." />
        {message && <FormMessage>{message} <Link href="/forgot-password">Ask for a new link</Link></FormMessage>}
        {!fromLink && (
          <>
            <Field label="UID" error={fields.uid} hint="Open the link in our email and this is filled in for you.">
              <Input value={uid} autoComplete="off" onChange={(e) => setUid(e.target.value)} />
            </Field>
            <Field label="Reset token" error={fields.token}>
              <Input value={token} autoComplete="off" onChange={(e) => setToken(e.target.value)} />
            </Field>
          </>
        )}
        <Field label="New password" error={fields.password} hint={password.length >= 10 ? "Good, that is long enough." : "At least 10 characters."}>
          <PasswordInput autoComplete="new-password" value={password} onChange={(e) => setPassword(e.target.value)} />
        </Field>
        <Button type="submit" size="lg" variant="cart" disabled={!hydrated} loading={busy}>{busy ? "Saving…" : "Save new password"}</Button>
      </form>
      <Link href="/login" className="pg-link inline-flex min-h-11 items-center justify-self-start">Back to sign in</Link>
    </>
  );
}
