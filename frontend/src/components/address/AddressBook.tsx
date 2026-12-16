"use client";

import React, { useRef, useState } from "react";
import { Button } from "@/components/ui/button";
import { Card, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { ApiError } from "@/services/api";
import { type Address, createAddress, deleteAddress, updateAddress } from "@/services/auth";
import { stateAfterPinChange } from "./pinState";
import { StateSelect } from "./StateSelect";
import { deliveryAddress, useSavedAddresses } from "./useSavedAddresses";

const EMPTY = {
  label: "Home", recipient_name: "", phone: "", line1: "", line2: "", city: "", state: "", pin_code: "",
};
type Form = typeof EMPTY;

export function AddressBook() {
  const { addresses, error: loadError, refresh } = useSavedAddresses(true);
  const [form, setForm] = useState<Form>(EMPTY);
  const [editing, setEditing] = useState<number | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [message, setMessage] = useState<string | null>(null);
  const formRef = useRef<HTMLFormElement>(null);

  const field = (name: keyof Form) => ({
    id: `address-${name}`,
    value: form[name],
    onChange: (event: React.ChangeEvent<HTMLInputElement | HTMLSelectElement>) => {
      const { value } = event.target;
      setForm((prev) => ({
        ...prev,
        ...(name === "pin_code" ? { state: stateAfterPinChange(prev.pin_code, value, prev.state) } : {}),
        [name]: value,
      }));
    },
  });

  async function run(action: () => Promise<unknown>, done: string) {
    setBusy(true);
    setError(null);
    setMessage(null);
    try {
      await action();
      setMessage(done);
      await refresh();
      return true;
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not save the change. Try again.");
      return false;
    } finally {
      setBusy(false);
    }
  }

  function reset() {
    setForm(EMPTY);
    setEditing(null);
  }

  async function handleSubmit(event: React.FormEvent) {
    event.preventDefault();
    const saved = editing === null
      ? await run(() => createAddress(form), "Address saved.")
      : await run(() => updateAddress(editing, form), "Address updated.");
    if (saved) reset();
  }

  function startEdit(address: Address) {
    setForm({ label: address.label, ...deliveryAddress(address) });
    setEditing(address.id);
    setError(null);
    setMessage(null);
    formRef.current?.querySelector("input")?.focus();
  }

  async function handleDelete(address: Address) {
    if ((await run(() => deleteAddress(address.id), "Address removed.")) && editing === address.id) reset();
  }

  return (
    <Card>
      <CardHeader>
        <CardTitle>Saved Addresses</CardTitle>
        <CardDescription>Your default address is filled in for you at checkout.</CardDescription>
      </CardHeader>
      {(error || loadError) && (
        <p role="alert" className="mb-4 rounded-md border border-red-500/40 bg-red-500/10 p-3 text-sm text-red-700 dark:text-red-300">
          {error || `Your addresses could not be loaded. ${loadError}`}
        </p>
      )}
      {message && (
        <p role="status" className="mb-4 rounded-md border border-primary/40 bg-primary/10 p-3 text-sm text-foreground">{message}</p>
      )}
      <div className="grid gap-6 md:grid-cols-2">
        <form ref={formRef} onSubmit={handleSubmit} className="space-y-3">
          <div className="grid grid-cols-2 gap-3">
            <div><Label htmlFor="address-label">Label</Label><Input {...field("label")} maxLength={50} required /></div>
            <div>
              <Label htmlFor="address-pin_code">PIN Code</Label>
              <Input {...field("pin_code")} pattern="[1-9][0-9]{5}" title="6 digits, not starting with 0" inputMode="numeric" autoComplete="postal-code" maxLength={6} placeholder="560001" required />
            </div>
          </div>
          <div><Label htmlFor="address-recipient_name">Recipient Name</Label><Input {...field("recipient_name")} autoComplete="name" maxLength={150} required /></div>
          <div><Label htmlFor="address-phone">Phone</Label><Input {...field("phone")} type="tel" autoComplete="tel" maxLength={20} required /></div>
          <div><Label htmlFor="address-line1">Address Line 1</Label><Input {...field("line1")} autoComplete="address-line1" maxLength={255} required /></div>
          <div><Label htmlFor="address-line2">Apartment, suite or landmark (optional)</Label><Input {...field("line2")} autoComplete="address-line2" maxLength={255} /></div>
          <div className="grid grid-cols-2 gap-3">
            <div><Label htmlFor="address-city">City</Label><Input {...field("city")} autoComplete="address-level2" maxLength={100} required /></div>
            <div><Label htmlFor="address-state">State</Label><StateSelect {...field("state")} required /></div>
          </div>
          <div className="flex gap-2">
            <Button type="submit" disabled={busy}>{editing === null ? "Add Address" : "Save Changes"}</Button>
            {editing !== null && <Button type="button" variant="outline" onClick={reset}>Cancel</Button>}
          </div>
        </form>

        <div className="space-y-3">
          {!addresses ? (
            !loadError && <p className="text-sm text-muted-foreground">Loading addresses...</p>
          ) : addresses.length === 0 ? (
            <p className="text-sm text-muted-foreground">No saved addresses yet.</p>
          ) : (
            <ul aria-label="Saved addresses" className="space-y-3">
              {addresses.map((address) => {
                const name = `${address.label}, ${address.line1}`;
                return (
                  <li key={address.id} className="rounded-md border border-border p-3 text-sm">
                    <p className="font-semibold">
                      {address.label} — {address.recipient_name}
                      {address.is_default && <span className="ml-2 rounded bg-primary/15 px-2 py-0.5 text-xs">Default</span>}
                    </p>
                    <p className="text-muted-foreground">{[address.line1, address.line2].filter(Boolean).join(", ")}</p>
                    <p className="text-muted-foreground">{address.city}, {address.state} - {address.pin_code}</p>
                    <p className="text-muted-foreground">{address.phone}</p>
                    <div className="mt-2 flex flex-wrap gap-1">
                      <Button type="button" variant="ghost" size="sm" disabled={busy} aria-label={`Edit ${name}`} onClick={() => startEdit(address)}>Edit</Button>
                      {!address.is_default && (
                        <Button type="button" variant="ghost" size="sm" disabled={busy} aria-label={`Make default: ${name}`}
                          onClick={() => run(() => updateAddress(address.id, { is_default: true }), "Default address changed.")}>
                          Make default
                        </Button>
                      )}
                      <Button type="button" variant="ghost" size="sm" disabled={busy} aria-label={`Remove ${name}`} onClick={() => handleDelete(address)}>Remove</Button>
                    </div>
                  </li>
                );
              })}
            </ul>
          )}
        </div>
      </div>
    </Card>
  );
}
