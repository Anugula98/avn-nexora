"use client";

import React, { useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { AuthCard, textLink } from "@/components/account/AuthCard";
import { ResendVerification } from "@/components/storefront/ResendVerification";
import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Field } from "@/components/ui/field";
import { Input } from "@/components/ui/input";
import { ApiError } from "@/services/api";
import { loginUser } from "@/services/auth";

export default function LoginPage() {
  const router = useRouter();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [totpCode, setTotpCode] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [unverified, setUnverified] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    setUnverified(null);
    setLoading(true);
    try {
      await loginUser({ email, password, totp_code: totpCode });
      router.push("/account");
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Login failed.");
      if (err instanceof ApiError && err.details?.code === "email_not_verified") {
        setUnverified(email);
      }
    } finally {
      setLoading(false);
    }
  }

  return (
    <AuthCard
      title="Sign In" text="See your orders, quotations and saved addresses."
      footer={(
        <>
          <Link href="/forgot-password" className={textLink}>Forgot password?</Link>
          <Link href="/register" className={textLink}>Create account</Link>
        </>
      )}
    >
      <form onSubmit={handleSubmit} className="space-y-4">
        {error && <Alert>{error}</Alert>}
        {unverified && <ResendVerification email={unverified} />}
        <Field label="Email">
          <Input id="email" type="email" autoComplete="username" required value={email} onChange={(e) => setEmail(e.target.value)} placeholder="you@example.com" />
        </Field>
        <Field label="Password">
          <Input id="password" type="password" autoComplete="current-password" required value={password} onChange={(e) => setPassword(e.target.value)} />
        </Field>
        <Field label="Authenticator Code" hint="Only if you use two-step sign-in.">
          <Input id="totp_code" inputMode="numeric" autoComplete="one-time-code" value={totpCode} onChange={(e) => setTotpCode(e.target.value)} placeholder="123456" />
        </Field>
        <Button type="submit" size="lg" className="w-full" loading={loading}>{loading ? "Signing in…" : "Sign In"}</Button>
      </form>
    </AuthCard>
  );
}
