"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { Button, buttonVariants } from "@/components/ui/button";
import { Card, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { ApiError } from "@/services/api";
import {
  Address,
  createAddress,
  deleteAddress,
  disableMfa,
  enableMfa,
  getMe,
  listAddresses,
  logoutUser,
  setupMfa,
  updateProfile,
  UserProfile,
} from "@/services/auth";

export default function AccountPage() {
  const router = useRouter();
  const [user, setUser] = useState<UserProfile | null>(null);
  const [addresses, setAddresses] = useState<Address[]>([]);
  const [fullName, setFullName] = useState("");
  const [phone, setPhone] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [message, setMessage] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);

  const [mfaSecret, setMfaSecret] = useState<string | null>(null);
  const [mfaCode, setMfaCode] = useState("");

  const [addrLabel, setAddrLabel] = useState("Home");
  const [recipientName, setRecipientName] = useState("");
  const [addrPhone, setAddrPhone] = useState("");
  const [line1, setLine1] = useState("");
  const [city, setCity] = useState("");
  const [stateName, setStateName] = useState("");
  const [pinCode, setPinCode] = useState("");

  useEffect(() => {
    async function load() {
      try {
        const me = await getMe();
        setUser(me.user);
        setFullName(me.user.full_name);
        setPhone(me.user.phone);
        const addrs = await listAddresses();
        setAddresses(addrs);
      } catch (err) {
        setError(err instanceof ApiError ? err.message : "Please sign in to view your account.");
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

  async function handleAddAddress(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    setMessage(null);
    try {
      const created = await createAddress({
        label: addrLabel,
        recipient_name: recipientName,
        phone: addrPhone,
        line1,
        city,
        state: stateName,
        pin_code: pinCode,
      });
      setAddresses((prev) => [created, ...prev]);
      setRecipientName("");
      setAddrPhone("");
      setLine1("");
      setCity("");
      setStateName("");
      setPinCode("");
      setMessage("Address saved.");
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to save address.");
    }
  }

  async function handleDeleteAddress(id: number) {
    setError(null);
    try {
      await deleteAddress(id);
      setAddresses((prev) => prev.filter((a) => a.id !== id));
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to delete address.");
    }
  }

  async function handleSetupMfa() {
    setError(null);
    try {
      const res = await setupMfa();
      setMfaSecret(res.secret);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to start MFA setup.");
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
      setMessage("Two-factor authentication enabled.");
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Invalid TOTP code.");
    }
  }

  async function handleDisableMfa(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    try {
      const res = await disableMfa(mfaCode);
      setUser(res.user);
      setMfaCode("");
      setMessage("Two-factor authentication disabled.");
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Invalid TOTP code.");
    }
  }

  async function handleLogout() {
    await logoutUser();
    router.push("/login");
  }

  if (loading) {
    return <p className="py-8 text-sm text-muted-foreground">Loading account...</p>;
  }

  if (!user) {
    return (
      <div className="mx-auto max-w-md py-8">
        <Card>
          <CardHeader>
            <CardTitle>Sign in required</CardTitle>
            <CardDescription>{error || "You must sign in to manage your account."}</CardDescription>
          </CardHeader>
          <Link href="/login" className={buttonVariants({ className: "w-full" })}>
            Go to Sign In
          </Link>
        </Card>
      </div>
    );
  }

  return (
    <div className="space-y-8 py-4">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold">Account Profile</h1>
          <p className="text-sm text-muted-foreground">
            {user.email} • Roles: {user.roles.join(", ") || "Customer"}
          </p>
        </div>
        <Button variant="outline" onClick={handleLogout}>
          Sign Out
        </Button>
      </div>

      <nav aria-label="Account" className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
        {[
          ["Orders and tracking", "/orders"],
          ["Quotations", "/quotes"],
          ["Uploaded models", "/account/models"],
          ["Wishlist", "/wishlist"],
          ["Personalised designs", "/personalised"],
          ["Invoices", "/account/invoices"],
          ["Returns", "/account/returns"],
          ["Support requests", "/support"],
        ].map(([label, href]) => (
          <Link key={href} href={href} className="rounded-md border border-border bg-surface px-4 py-3 text-sm font-semibold hover:border-primary">
            {label}
          </Link>
        ))}
      </nav>

      {error && (
        <div role="alert" className="rounded-md border border-red-500/40 bg-red-500/10 p-3 text-sm text-red-700 dark:text-red-300">
          {error}
        </div>
      )}
      {message && (
        <div role="status" className="rounded-md border border-primary/40 bg-primary/10 p-3 text-sm text-foreground">
          {message}
        </div>
      )}

      <div className="grid gap-6 md:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle>Profile Details</CardTitle>
            <CardDescription>Update your contact information.</CardDescription>
          </CardHeader>
          <form onSubmit={handleProfileSave} className="space-y-4">
            <div>
              <Label htmlFor="full_name">Full Name</Label>
              <Input id="full_name" value={fullName} onChange={(e) => setFullName(e.target.value)} />
            </div>
            <div>
              <Label htmlFor="phone">Phone</Label>
              <Input id="phone" value={phone} onChange={(e) => setPhone(e.target.value)} />
            </div>
            <Button type="submit">Save Profile</Button>
          </form>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Two-Factor Authentication (TOTP)</CardTitle>
            <CardDescription>
              Status: {user.mfa_enabled ? "Enabled" : "Disabled"}
            </CardDescription>
          </CardHeader>
          {!user.mfa_enabled ? (
            <div className="space-y-4">
              {!mfaSecret ? (
                <Button type="button" onClick={handleSetupMfa}>
                  Set Up TOTP MFA
                </Button>
              ) : (
                <form onSubmit={handleEnableMfa} className="space-y-3">
                  <p className="text-sm text-muted-foreground">
                    Add this secret to your authenticator app:{" "}
                    <code className="rounded bg-muted px-2 py-1 text-foreground">{mfaSecret}</code>
                  </p>
                  <div>
                    <Label htmlFor="mfa_enable_code">Verification Code</Label>
                    <Input
                      id="mfa_enable_code"
                      required
                      value={mfaCode}
                      onChange={(e) => setMfaCode(e.target.value)}
                    />
                  </div>
                  <Button type="submit">Verify &amp; Enable MFA</Button>
                </form>
              )}
            </div>
          ) : (
            <form onSubmit={handleDisableMfa} className="space-y-3">
              <div>
                <Label htmlFor="mfa_disable_code">Authenticator Code</Label>
                <Input
                  id="mfa_disable_code"
                  required
                  value={mfaCode}
                  onChange={(e) => setMfaCode(e.target.value)}
                />
              </div>
              <Button type="submit" variant="destructive">
                Disable MFA
              </Button>
            </form>
          )}
        </Card>
      </div>

      <Card>
        <CardHeader>
          <CardTitle>Saved Addresses</CardTitle>
          <CardDescription>Manage delivery addresses with 6-digit Indian PIN codes.</CardDescription>
        </CardHeader>
        <div className="grid gap-6 md:grid-cols-2">
          <form onSubmit={handleAddAddress} className="space-y-3">
            <div className="grid grid-cols-2 gap-3">
              <div>
                <Label htmlFor="addr_label">Label</Label>
                <Input id="addr_label" value={addrLabel} onChange={(e) => setAddrLabel(e.target.value)} required />
              </div>
              <div>
                <Label htmlFor="pin_code">PIN Code</Label>
                <Input
                  id="pin_code"
                  value={pinCode}
                  onChange={(e) => setPinCode(e.target.value)}
                  pattern="\d{6}"
                  placeholder="560001"
                  required
                />
              </div>
            </div>
            <div>
              <Label htmlFor="recipient_name">Recipient Name</Label>
              <Input id="recipient_name" value={recipientName} onChange={(e) => setRecipientName(e.target.value)} required />
            </div>
            <div>
              <Label htmlFor="addr_phone">Phone</Label>
              <Input id="addr_phone" value={addrPhone} onChange={(e) => setAddrPhone(e.target.value)} required />
            </div>
            <div>
              <Label htmlFor="line1">Address Line 1</Label>
              <Input id="line1" value={line1} onChange={(e) => setLine1(e.target.value)} required />
            </div>
            <div className="grid grid-cols-2 gap-3">
              <div>
                <Label htmlFor="city">City</Label>
                <Input id="city" value={city} onChange={(e) => setCity(e.target.value)} required />
              </div>
              <div>
                <Label htmlFor="state">State</Label>
                <Input id="state" value={stateName} onChange={(e) => setStateName(e.target.value)} required />
              </div>
            </div>
            <Button type="submit">Add Address</Button>
          </form>

          <div className="space-y-3">
            {addresses.length === 0 ? (
              <p className="text-sm text-muted-foreground">No saved addresses yet.</p>
            ) : (
              addresses.map((addr) => (
                <div
                  key={addr.id}
                  className="flex items-start justify-between rounded-md border border-border p-3"
                >
                  <div className="text-sm">
                    <p className="font-semibold">
                      {addr.label} — {addr.recipient_name}
                    </p>
                    <p className="text-muted-foreground">{addr.line1}</p>
                    <p className="text-muted-foreground">
                      {addr.city}, {addr.state} - {addr.pin_code}
                    </p>
                  </div>
                  <Button
                    type="button"
                    variant="ghost"
                    size="sm"
                    onClick={() => handleDeleteAddress(addr.id)}
                  >
                    Remove
                  </Button>
                </div>
              ))
            )}
          </div>
        </div>
      </Card>
    </div>
  );
}
