"use client";

import { useState, useSyncExternalStore, type FormEvent } from "react";
import Link from "next/link";
import { ResendVerification } from "@/components/storefront/ResendVerification";
import { Button } from "@/components/ui/button";
import { Checkbox } from "@/components/ui/checkbox";
import { Field } from "@/components/ui/field";
import { Input } from "@/components/ui/input";
import { useHydrated } from "@/hooks/useHydrated";
import { authMessage, checks, fieldErrors, useFormErrors } from "@/lib/authForm";
import { signInHref } from "@/lib/safeNext";
import { registerUser, SIGNUP_EMAIL_KEY } from "@/services/auth";
import { AuthTitle } from "./AuthFrame";
import { FormMessage } from "./FormMessage";
import { PasswordInput } from "./PasswordInput";

const noChanges = () => () => undefined;

function readSignupEmail(): string {
  try {
    return sessionStorage.getItem(SIGNUP_EMAIL_KEY) ?? "";
  } catch {
    return "";
  }
}

/** `policies`: those that can be read now. A link to one that is not published would open an error page. */
export function RegisterForm({ next, policies }: { next: string; policies: string[] }) {
  // Coming from a guest order's confirmation: start with the email used there, until typed over.
  const savedEmail = useSyncExternalStore(noChanges, readSignupEmail, () => "");
  const hydrated = useHydrated();
  const [typedEmail, setEmail] = useState<string | null>(null);
  const email = typedEmail ?? savedEmail;
  const [password, setPassword] = useState("");
  const [name, setName] = useState("");
  const [phone, setPhone] = useState("");
  const [adult, setAdult] = useState(false);
  const [registered, setRegistered] = useState("");
  const [busy, setBusy] = useState(false);
  const { form, fields, message, setErrors } = useFormErrors();
  const signIn = signInHref(next === "/account" ? null : next);

  async function handleSubmit(event: FormEvent) {
    event.preventDefault();
    const wrong = { name: checks.name(name), email: checks.email(email), phone: checks.phone(phone), password: checks.newPassword(password) };
    setErrors(wrong);
    if (Object.values(wrong).some(Boolean)) return;
    if (!adult) return setErrors({}, "Tick the box to confirm that you are 18 or older.");
    setBusy(true);
    try {
      await registerUser({ email: email.trim(), password, full_name: name.trim(), phone: phone.trim() });
      setPassword("");
      setRegistered(email.trim());
      try { sessionStorage.removeItem(SIGNUP_EMAIL_KEY); } catch { /* storage blocked */ }
    } catch (error) {
      const found = fieldErrors(error, { full_name: "name", email: "email", phone: "phone", password: "password" });
      setErrors(found, Object.keys(found).length ? "" : authMessage(error, "Could not create your account. Try again."));
    } finally {
      setBusy(false);
    }
  }

  if (registered) {
    return (
      <div className="grid gap-4">
        <div role="status"><AuthTitle title="Check your email" text={<>We sent a link to <strong className="break-all text-foreground">{registered}</strong>. Open it to confirm your address, then sign in.</>} /></div>
        <ResendVerification email={registered} />
        <div className="flex flex-wrap gap-x-6">
          <Link href={signIn} className="pg-link inline-flex min-h-11 items-center">Sign in</Link>
          <Link href="/verify-email" className="pg-link inline-flex min-h-11 items-center">Enter the code by hand</Link>
        </div>
      </div>
    );
  }

  const long = password.length >= 10;
  const links = [["terms", "Terms & Conditions"], ["privacy", "Privacy Policy"]].filter(([slug]) => policies.includes(slug));
  return (
    <>
      <form ref={form} onSubmit={handleSubmit} noValidate className="grid gap-4">
        <AuthTitle title="Create an account" text="You can also order without one." />
        <FormMessage>{message}</FormMessage>
        <Field label="Full name" error={fields.name}>
          <Input autoComplete="name" maxLength={150} value={name} onChange={(e) => setName(e.target.value)} />
        </Field>
        <div className="grid gap-4 sm:grid-cols-2">
          <Field label="Email" error={fields.email}>
            <Input type="email" autoComplete="email" value={email} onChange={(e) => setEmail(e.target.value)} placeholder="you@example.com" />
          </Field>
          <Field label="Phone" error={fields.phone}>
            <Input type="tel" inputMode="tel" autoComplete="tel" maxLength={20} value={phone} onChange={(e) => setPhone(e.target.value)} placeholder="+91 98765 43210" />
          </Field>
        </div>
        <Field label="Password" error={fields.password} hint={long ? "Good, that is long enough." : "At least 10 characters."}>
          <PasswordInput autoComplete="new-password" value={password} onChange={(e) => setPassword(e.target.value)} />
        </Field>
        <div aria-hidden="true" className="-mt-2 h-1.5 overflow-hidden rounded-full bg-muted">
          <div className={`h-full rounded-full ${long ? "bg-success" : "bg-warning"}`} style={{ width: `${Math.min(100, password.length * 10)}%` }} />
        </div>
        <Checkbox checked={adult} onChange={(e) => setAdult(e.target.checked)}>
          I am 18 or older{!!links.length && <>, and I accept the {links.map(([slug, label], index) => <span key={slug}>{index > 0 && " and "}<Link href={`/legal/${slug}`} target="_blank" className="pg-link underline">{label}</Link></span>)}</>}.
        </Checkbox>
        <Button type="submit" size="lg" variant="cart" disabled={!hydrated} loading={busy}>{busy ? "Creating your account…" : "Create account"}</Button>
      </form>
      <p className="text-muted-foreground">Already have an account? <Link href={signIn} className="pg-link inline-flex min-h-11 items-center">Sign in</Link></p>
    </>
  );
}
