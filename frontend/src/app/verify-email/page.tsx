"use client";

import React, { Suspense, useState } from "react";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { AuthCard, textLink } from "@/components/account/AuthCard";
import { ResendVerification } from "@/components/storefront/ResendVerification";
import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Field } from "@/components/ui/field";
import { icons } from "@/components/ui/icons";
import { Input } from "@/components/ui/input";
import { Skeleton } from "@/components/ui/skeleton";
import { ApiError } from "@/services/api";
import { verifyEmail } from "@/services/auth";

function VerifyEmailForm() {
  const searchParams = useSearchParams();
  const [token, setToken] = useState(searchParams.get("token") || "");
  const [fromLink] = useState(!!token); // the link in the email fills it in
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    setSuccess(null);
    setLoading(true);
    try {
      const res = await verifyEmail(token);
      const added = res.guest_orders_added ?? 0;
      setSuccess(added > 0
        ? `${res.detail} ${added === 1 ? "Your earlier order is" : `Your ${added} earlier orders are`} now under your orders.`
        : res.detail);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Verification failed.");
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="space-y-6">
      <form onSubmit={handleSubmit} className="space-y-4">
        {error && <Alert>{error}</Alert>}
        {success && <Alert tone="success">{success} <Link href="/login">Sign in now</Link></Alert>}
        {!fromLink && (
          <Field label="Verification Token" hint="Open the link in our email and this is filled in for you.">
            <Input id="token" required value={token} onChange={(e) => setToken(e.target.value)} />
          </Field>
        )}
        {!success && <Button type="submit" size="lg" className="w-full" loading={loading}>{loading ? "Verifying…" : "Verify Email"}</Button>}
      </form>
      {!success && <ResendVerification />}
    </div>
  );
}

export default function VerifyEmailPage() {
  return (
    <AuthCard
      title="Verify Email" text="Confirm your email address, then you can sign in." icon={icons.done}
      footer={<Link href="/login" className={textLink}>Back to sign in</Link>}
    >
      <Suspense fallback={<Skeleton className="h-44" />}>
        <VerifyEmailForm />
      </Suspense>
    </AuthCard>
  );
}
