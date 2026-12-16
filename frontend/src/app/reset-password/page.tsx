"use client";

import React, { Suspense, useState } from "react";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { AuthCard, textLink } from "@/components/account/AuthCard";
import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Field } from "@/components/ui/field";
import { icons } from "@/components/ui/icons";
import { Input } from "@/components/ui/input";
import { Skeleton } from "@/components/ui/skeleton";
import { ApiError } from "@/services/api";
import { confirmPasswordReset } from "@/services/auth";

function ResetPasswordForm() {
  const searchParams = useSearchParams();
  const [uid, setUid] = useState(searchParams.get("uid") || "");
  const [token, setToken] = useState(searchParams.get("token") || "");
  // The link in the email fills these in. The boxes are only for someone who copies them by hand.
  const [fromLink] = useState(!!uid && !!token);
  const [newPassword, setNewPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    setSuccess(null);
    setLoading(true);
    try {
      const res = await confirmPasswordReset({ uid, token, new_password: newPassword });
      setSuccess(res.detail);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Reset failed.");
    } finally {
      setLoading(false);
    }
  }

  return (
    <form onSubmit={handleSubmit} className="space-y-4">
      {error && <Alert>{error}{fromLink && <> <Link href="/forgot-password">Ask for a new link</Link></>}</Alert>}
      {success && <Alert tone="success">{success} <Link href="/login">Sign in</Link></Alert>}
      {!fromLink && (
        <>
          <Field label="UID" hint="Open the link in our email and this is filled in for you.">
            <Input id="uid" required value={uid} onChange={(e) => setUid(e.target.value)} />
          </Field>
          <Field label="Reset Token">
            <Input id="token" required value={token} onChange={(e) => setToken(e.target.value)} />
          </Field>
        </>
      )}
      <Field label="New Password" hint="At least 10 characters.">
        <Input id="new_password" type="password" autoComplete="new-password" required minLength={10} value={newPassword} onChange={(e) => setNewPassword(e.target.value)} />
      </Field>
      <Button type="submit" size="lg" className="w-full" loading={loading}>{loading ? "Updating…" : "Reset Password"}</Button>
    </form>
  );
}

export default function ResetPasswordPage() {
  return (
    <AuthCard
      title="Reset Password" text="Choose a new password for your account." icon={icons.securePayment}
      footer={<Link href="/login" className={textLink}>Back to sign in</Link>}
    >
      <Suspense fallback={<Skeleton className="h-44" />}>
        <ResetPasswordForm />
      </Suspense>
    </AuthCard>
  );
}
