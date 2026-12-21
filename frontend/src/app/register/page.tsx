"use client";

import React, { useState, useSyncExternalStore } from "react";
import Link from "next/link";
import { AuthCard, textLink } from "@/components/account/AuthCard";
import { ResendVerification } from "@/components/storefront/ResendVerification";
import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Field } from "@/components/ui/field";
import { Input } from "@/components/ui/input";
import { ApiError } from "@/services/api";
import { registerUser, SIGNUP_EMAIL_KEY } from "@/services/auth";

const noChanges = () => () => undefined;

function readSignupEmail(): string {
  try {
    return sessionStorage.getItem(SIGNUP_EMAIL_KEY) ?? "";
  } catch {
    return "";
  }
}

export default function RegisterPage() {
  // Coming from a guest order's confirmation: start with the email used there, until typed over.
  const savedEmail = useSyncExternalStore(noChanges, readSignupEmail, () => "");
  const [typedEmail, setEmail] = useState<string | null>(null);
  const email = typedEmail ?? savedEmail;
  const [password, setPassword] = useState("");
  const [fullName, setFullName] = useState("");
  const [phone, setPhone] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState<string | null>(null);
  const [registered, setRegistered] = useState("");
  const [loading, setLoading] = useState(false);

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    setSuccess(null);
    setLoading(true);
    try {
      const res = await registerUser({ email, password, full_name: fullName, phone });
      setSuccess(res.detail);
      setRegistered(email);
      try { sessionStorage.removeItem(SIGNUP_EMAIL_KEY); } catch { /* storage blocked */ }
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Registration failed.");
    } finally {
      setLoading(false);
    }
  }

  return (
    <AuthCard
      title="Create Account" text="Save your addresses and follow your orders in one place."
      footer={<p>Already have an account? <Link href="/login" className={textLink}>Sign In</Link></p>}
    >
      <form onSubmit={handleSubmit} className="space-y-4">
        {error && <Alert>{error}</Alert>}
        {success && <Alert tone="success">{success} <Link href="/verify-email">Verify email</Link></Alert>}
        {success && <ResendVerification key={registered} email={registered} />}
        <Field label="Full Name">
          <Input id="full_name" autoComplete="name" value={fullName} onChange={(e) => setFullName(e.target.value)} />
        </Field>
        <Field label="Email">
          <Input id="email" type="email" autoComplete="email" required value={email} onChange={(e) => setEmail(e.target.value)} placeholder="you@example.com" />
        </Field>
        <Field label="Phone">
          <Input id="phone" type="tel" autoComplete="tel" value={phone} onChange={(e) => setPhone(e.target.value)} placeholder="+919876543210" />
        </Field>
        <Field label="Password" hint="At least 10 characters.">
          <Input id="password" type="password" autoComplete="new-password" required minLength={10} value={password} onChange={(e) => setPassword(e.target.value)} />
        </Field>
        <Button type="submit" size="lg" className="w-full" loading={loading}>{loading ? "Creating account…" : "Register"}</Button>
      </form>
    </AuthCard>
  );
}
