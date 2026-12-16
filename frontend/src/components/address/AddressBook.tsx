"use client";

import React, { useRef, useState } from "react";
import { Alert } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Field } from "@/components/ui/field";
import { Input } from "@/components/ui/input";
import { Loading, SkeletonRows } from "@/components/ui/skeleton";
import { ApiError } from "@/services/api";
import { type Address, createAddress, deleteAddress, updateAddress } from "@/services/auth";
import { AddressFields } from "./AddressFields";
import { deliveryAddress, useSavedAddresses } from "./useSavedAddresses";

const EMPTY = {
  label: "Home", recipient_name: "", phone: "", line1: "", line2: "", city: "", state: "", pin_code: "",
};

export function AddressBook() {
  const { addresses, error: loadError, refresh } = useSavedAddresses(true);
  const [form, setForm] = useState(EMPTY);
  const [editing, setEditing] = useState<number | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [message, setMessage] = useState<string | null>(null);
  const formRef = useRef<HTMLFormElement>(null);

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
      {(error || loadError) && <Alert className="mb-4">{error || `Your addresses could not be loaded. ${loadError}`}</Alert>}
      {message && <Alert tone="success" className="mb-4">{message}</Alert>}
      <div className="grid items-start gap-8 lg:grid-cols-2">
        <div>
          {!addresses ? (
            !loadError && <Loading label="Loading addresses…"><SkeletonRows count={2} /></Loading>
          ) : addresses.length === 0 ? (
            <p className="rounded-lg border border-dashed border-input p-6 text-center text-muted-foreground">No saved addresses yet.</p>
          ) : (
            <ul aria-label="Saved addresses" className="space-y-4">
              {addresses.map((address) => {
                const name = `${address.label}, ${address.line1}`;
                return (
                  <li key={address.id} className="rounded-lg border border-border p-4 text-sm">
                    <p className="flex flex-wrap items-center gap-2 text-base font-semibold">
                      {address.label} {address.is_default && <Badge tone="success">Default</Badge>}
                    </p>
                    <p className="mt-2 font-medium">{address.recipient_name}</p>
                    <p className="text-muted-foreground">{[address.line1, address.line2].filter(Boolean).join(", ")}</p>
                    <p className="text-muted-foreground">{address.city}, {address.state} - {address.pin_code}</p>
                    <p className="text-muted-foreground">{address.phone}</p>
                    <div className="-mb-2 -ml-3 mt-2 flex flex-wrap">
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

        <form ref={formRef} onSubmit={handleSubmit} className="space-y-4">
          <h3 className="text-lg font-bold">{editing === null ? "Add an address" : "Edit this address"}</h3>
          <Field label="Label" hint="For example Home or Office.">
            <Input value={form.label} onChange={(event) => setForm((prev) => ({ ...prev, label: event.target.value }))} maxLength={50} required />
          </Field>
          <AddressFields value={form} onChange={(changed) => setForm((prev) => ({ ...prev, ...changed }))} />
          <div className="flex flex-wrap gap-3">
            <Button type="submit" loading={busy}>{editing === null ? "Add Address" : "Save Changes"}</Button>
            {editing !== null && <Button type="button" variant="outline" onClick={reset}>Cancel</Button>}
          </div>
        </form>
      </div>
    </Card>
  );
}
