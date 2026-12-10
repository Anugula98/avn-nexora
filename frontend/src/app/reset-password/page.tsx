"use client";

import React, { Suspense, useState } from "react";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { Button } from "@/components/ui/button";
import { Card, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { ApiError } from "@/services/api";
import { confirmPasswordReset } from "@/services/auth";

function ResetPasswordForm() {
  const searchParams = useSearchParams();
  const [uid, setUid] = useState(searchParams.get("uid") || "");
  const [token, setToken] = useState(searchParams.get("token") || "");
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
    <Card>
      <CardHeader>
        <CardTitle as="h1">Reset Password</CardTitle>
        <CardDescription>Choose a new strong password for your account.</CardDescription>
      </CardHeader>
      <form onSubmit={handleSubmit} className="space-y-4">
        {error && (
          <div role="alert" className="rounded-md border border-red-500/40 bg-red-500/10 p-3 text-sm text-red-700 dark:text-red-300">
            {error}
          </div>
        )}
        {success && (
          <div role="status" className="rounded-md border border-primary/40 bg-primary/10 p-3 text-sm text-foreground">
            {success}{" "}
            <Link href="/login" className="font-semibold text-primary underline">
              Sign in
            </Link>
          </div>
        )}
        <div>
          <Label htmlFor="uid">UID</Label>
          <Input id="uid" required value={uid} onChange={(e) => setUid(e.target.value)} />
        </div>
        <div>
          <Label htmlFor="token">Reset Token</Label>
          <Input id="token" required value={token} onChange={(e) => setToken(e.target.value)} />
        </div>
        <div>
          <Label htmlFor="new_password">New Password (min 10 characters)</Label>
          <Input
            id="new_password"
            type="password"
            required
            minLength={10}
            value={newPassword}
            onChange={(e) => setNewPassword(e.target.value)}
          />
        </div>
        <Button type="submit" className="w-full" disabled={loading}>
          {loading ? "Updating..." : "Reset Password"}
        </Button>
      </form>
    </Card>
  );
}

export default function ResetPasswordPage() {
  return (
    <div className="mx-auto max-w-md py-8">
      <Suspense fallback={<div className="text-sm text-muted-foreground">Loading...</div>}>
        <ResetPasswordForm />
      </Suspense>
    </div>
  );
}
