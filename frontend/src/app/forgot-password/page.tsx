"use client";

import React, { useState } from "react";
import Link from "next/link";
import { AuthCard, textLink } from "@/components/account/AuthCard";
import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Field } from "@/components/ui/field";
import { icons } from "@/components/ui/icons";
import { Input } from "@/components/ui/input";
import { ApiError } from "@/services/api";
import { requestPasswordReset } from "@/services/auth";

export default function ForgotPasswordPage() {
  const [email, setEmail] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    setSuccess(null);
    setLoading(true);
    try {
      const res = await requestPasswordReset(email);
      setSuccess(res.detail);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Request failed.");
    } finally {
      setLoading(false);
    }
  }

  return (
    <AuthCard
      title="Forgot Password" text="Enter your email address. We will send you a link to choose a new password." icon={icons.securePayment}
      footer={<Link href="/login" className={textLink}>Back to sign in</Link>}
    >
      <form onSubmit={handleSubmit} className="space-y-4">
        {error && <Alert>{error}</Alert>}
        {success && <Alert tone="success">{success} <Link href="/reset-password">Enter the code by hand</Link></Alert>}
        <Field label="Email">
          <Input id="email" type="email" autoComplete="email" required value={email} onChange={(e) => setEmail(e.target.value)} placeholder="you@example.com" />
        </Field>
        <Button type="submit" size="lg" className="w-full" loading={loading}>{loading ? "Sending…" : "Send Reset Link"}</Button>
      </form>
    </AuthCard>
  );
}
