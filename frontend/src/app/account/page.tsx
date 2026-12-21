"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { AccountShell } from "@/components/account/AccountShell";
import { accountPages } from "@/components/account/accountPages";
import { PrivacyCard } from "@/components/account/PrivacyCard";
import { AddressBook } from "@/components/address/AddressBook";
import { Alert } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Field } from "@/components/ui/field";
import { Input } from "@/components/ui/input";
import { Loading, Skeleton, SkeletonRows } from "@/components/ui/skeleton";
import { ErrorState, SignInNeeded } from "@/components/ui/states";
import { ApiError } from "@/services/api";
import {
  disableMfa,
  enableMfa,
  getMe,
  logoutUser,
  setupMfa,
  updateProfile,
  UserProfile,
} from "@/services/auth";

export default function AccountPage() {
  const router = useRouter();
  const [user, setUser] = useState<UserProfile | null>(null);
  const [fullName, setFullName] = useState("");
  const [phone, setPhone] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [message, setMessage] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [signedOut, setSignedOut] = useState(false);
  const [deleted, setDeleted] = useState(false);

  const [mfaSecret, setMfaSecret] = useState<string | null>(null);
  const [mfaCode, setMfaCode] = useState("");

  useEffect(() => {
    async function load() {
      try {
        const me = await getMe();
        setUser(me.user);
        setFullName(me.user.full_name);
        setPhone(me.user.phone);
      } catch (err) {
        if (err instanceof ApiError && [401, 403].includes(err.status)) setSignedOut(true);
        else setError(err instanceof ApiError ? err.message : "Please try again in a moment.");
      } finally {
        setLoading(false);
      }
    }
    load();
  }, []);

  async function handleProfileSave(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    setMessage(null);
    try {
      const res = await updateProfile({ full_name: fullName, phone });
      setUser(res.user);
      setMessage("Profile updated.");
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to update profile.");
    }
  }

  async function handleSetupMfa() {
    setError(null);
    try {
      const res = await setupMfa();
      setMfaSecret(res.secret);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Two-step sign-in could not be set up.");
    }
  }

  async function handleEnableMfa(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    try {
      const res = await enableMfa(mfaCode);
      setUser(res.user);
      setMfaSecret(null);
      setMfaCode("");
      setMessage("Two-step sign-in is on.");
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "This code is not correct.");
    }
  }

  async function handleDisableMfa(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    try {
      const res = await disableMfa(mfaCode);
      setUser(res.user);
      setMfaCode("");
      setMessage("Two-step sign-in is off.");
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "This code is not correct.");
    }
  }

  async function handleLogout() {
    await logoutUser();
    router.push("/login");
  }

  if (loading) {
    return (
      <Loading label="Loading account…" className="space-y-6 py-4">
        <Skeleton className="h-12 w-64" />
        <SkeletonRows />
      </Loading>
    );
  }

  if (deleted) {
    return (
      <div className="mx-auto max-w-xl py-4 md:py-10">
        <h1 className="mb-4 text-3xl font-bold tracking-tight">Account deleted</h1>
        <Alert tone="success">Your account is deleted and you are signed out.</Alert>
      </div>
    );
  }

  if (!user) {
    return (
      <div className="mx-auto max-w-xl py-4 md:py-10">
        {signedOut ? <SignInNeeded what="see your account" heading="h1" />
          : <ErrorState title="Your account could not be loaded" text={error ?? undefined} heading="h1" onRetry={() => window.location.reload()} />}
      </div>
    );
  }

  const staffRoles = user.roles.filter((role) => role !== "Customer");
  return (
    <AccountShell className="space-y-8">
      <h1 className="text-3xl font-bold tracking-tight md:text-4xl">Your account</h1>

      <Card className="flex flex-wrap items-center gap-4">
        <span aria-hidden="true" className="grid size-16 shrink-0 place-items-center rounded-full bg-primary/10 font-display text-2xl font-bold text-primary">
          {(user.full_name || user.email).charAt(0).toUpperCase()}
        </span>
        <div className="min-w-0 flex-1 basis-40">
          {user.full_name && <p className="break-words text-lg font-bold">{user.full_name}</p>}
          <p className="break-all text-muted-foreground">{user.email}</p>
          {staffRoles.length > 0 && <p className="text-sm text-muted-foreground">Roles: {staffRoles.join(", ")}</p>}
        </div>
        <Button variant="outline" onClick={handleLogout}>Sign Out</Button>
      </Card>

      {/* Wide screens have the same links in the menu on the left. */}
      <nav aria-label="Account" className="lg:hidden">
        <ul className="grid grid-cols-2 gap-3 sm:gap-4">
          {accountPages.map(({ label, text, href, icon: Icon }) => (
            <li key={href}>
              <Link href={href} className="flex h-full flex-col gap-3 rounded-lg border border-border bg-surface p-4 hover:border-primary sm:flex-row sm:items-center">
                <span className="grid size-11 shrink-0 place-items-center rounded-md bg-muted text-primary"><Icon size={20} aria-hidden="true" /></span>
                <span className="min-w-0">
                  <span className="block font-semibold">{label}</span>
                  <span className="block text-sm text-muted-foreground">{text}</span>
                </span>
              </Link>
            </li>
          ))}
        </ul>
      </nav>

      {error && <Alert>{error}</Alert>}
      {message && <Alert tone="success">{message}</Alert>}

      <div className="grid items-start gap-6 md:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle>Your details</CardTitle>
            <CardDescription>The name and phone number on your account.</CardDescription>
          </CardHeader>
          <form onSubmit={handleProfileSave} className="space-y-4">
            <Field label="Full Name">
              <Input id="full_name" autoComplete="name" value={fullName} onChange={(e) => setFullName(e.target.value)} />
            </Field>
            <Field label="Phone">
              <Input id="phone" type="tel" autoComplete="tel" value={phone} onChange={(e) => setPhone(e.target.value)} />
            </Field>
            <Button type="submit">Save Profile</Button>
          </form>
        </Card>

        <Card>
          <CardHeader>
            <div className="flex flex-wrap items-center justify-between gap-2">
              <CardTitle>Two-step sign-in</CardTitle>
              <Badge tone={user.mfa_enabled ? "success" : "neutral"}>{user.mfa_enabled ? "On" : "Off"}</Badge>
            </div>
            <CardDescription>A code from an authenticator app on your phone, as well as your password.</CardDescription>
          </CardHeader>
          {user.mfa_enabled ? (
            <form onSubmit={handleDisableMfa} className="space-y-4">
              <Field label="Authenticator Code">
                <Input id="mfa_disable_code" inputMode="numeric" autoComplete="one-time-code" required value={mfaCode} onChange={(e) => setMfaCode(e.target.value)} />
              </Field>
              <Button type="submit" variant="destructive">Turn off</Button>
            </form>
          ) : !mfaSecret ? (
            <Button type="button" variant="outline" onClick={handleSetupMfa}>Set up</Button>
          ) : (
            <form onSubmit={handleEnableMfa} className="space-y-4">
              <div className="rounded-md bg-muted p-4 text-sm">
                <p>Add this secret key to your authenticator app:</p>
                <code className="mt-1 block select-all break-all text-base">{mfaSecret}</code>
              </div>
              <Field label="Verification Code">
                <Input id="mfa_enable_code" inputMode="numeric" autoComplete="one-time-code" required value={mfaCode} onChange={(e) => setMfaCode(e.target.value)} />
              </Field>
              <Button type="submit">Check the code and turn on</Button>
            </form>
          )}
        </Card>
      </div>

      <AddressBook />

      <PrivacyCard canDelete={staffRoles.length === 0} onDeleted={() => setDeleted(true)} />
    </AccountShell>
  );
}
