"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { AccountShell } from "@/components/account/AccountShell";
import { LiveNote } from "@/components/account/LiveNote";
import { Picture } from "@/components/account/Picture";
import { Alert } from "@/components/ui/alert";
import { StatusBadge } from "@/components/ui/badge";
import { Button, buttonVariants } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Field } from "@/components/ui/field";
import { icons } from "@/components/ui/icons";
import { fileInput, Input } from "@/components/ui/input";
import { PageHeader } from "@/components/ui/page-header";
import { Select } from "@/components/ui/select";
import { EmptyState, ErrorState, SignInNeeded } from "@/components/ui/states";
import { Textarea } from "@/components/ui/textarea";
import { usePolling } from "@/hooks/usePolling";
import { useSignedIn } from "@/hooks/useSignedIn";
import { ACCOUNT_POLL_MS, withLatest } from "@/lib/accountRecords";
import { ApiError } from "@/services/api";
import {
  approvePersonalisedDesign,
  createPersonalisedOrder,
  getPersonalisedAssetLink,
  listPersonalisedOrders,
  listPersonalisedTypes,
  type PersonalisedOrderDto,
  type PersonalisedProductTypeDto,
  requestPersonalisedRevision,
  uploadPersonalisedReference,
} from "@/services/personalised";

export default function PersonalisedProductsPage() {
  const [types, setTypes] = useState<PersonalisedProductTypeDto[]>([]);
  const [orders, setOrders] = useState<PersonalisedOrderDto[]>([]);
  const [ordersState, setOrdersState] = useState<"loading" | "ready" | "failed">("loading");
  const signedIn = useSignedIn();
  const [selectedCode, setSelectedCode] = useState("");
  const [customText, setCustomText] = useState("");
  const [optionValues, setOptionValues] = useState<Record<string, string>>({});
  const [error, setError] = useState("");
  const [typesFailed, setTypesFailed] = useState(false);
  const [notOffered, setNotOffered] = useState(false);
  const [busy, setBusy] = useState(false);
  const [assetsBusy, setAssetsBusy] = useState<string | null>(null);
  const [message, setMessage] = useState("");

  useEffect(() => {
    let active = true;
    listPersonalisedTypes()
      .then((res) => {
        if (!active) return;
        setTypes(res);
        if (res.length > 0) setSelectedCode(res[0].code);
      })
      .catch((err) => {
        if (!active) return;
        // 404: new personalised requests are switched off until they have a price (PROD-099).
        if (err instanceof ApiError && err.status === 404) setNotOffered(true);
        else setTypesFailed(true);
      });
    return () => { active = false; };
  }, []);

  useEffect(() => {
    if (!signedIn) return;
    let active = true;
    listPersonalisedOrders().then(
      // Keep an order made while this list was on its way.
      (res) => {
        if (!active) return;
        setOrders((shown) => withLatest(shown, res));
        setOrdersState("ready");
      },
      () => { if (active) setOrdersState("failed"); },
    );
    return () => { active = false; };
  }, [signedIn]);

  const live = orders.some((order) => ["submitted", "revision_requested", "approved"].includes(order.status));
  usePolling(async (signal) => {
    const latest = await listPersonalisedOrders(signal);
    if (!signal.aborted) setOrders((shown) => withLatest(shown, latest));
  }, live, false, ACCOUNT_POLL_MS);

  const selectedType = types.find((t) => t.code === selectedCode) ?? null;

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    if (!selectedCode) return;
    setBusy(true);
    setError("");
    setMessage("");
    try {
      const created = await createPersonalisedOrder({
        product_type_code: selectedCode,
        custom_text: customText,
        option_values: optionValues,
      });
      setOrders((prev) => [created, ...prev]);
      setCustomText("");
      setOptionValues({});
      setMessage(`Design request ${created.order_number} was submitted. You can attach a reference below.`);
    } catch (err) {
      setError(
        err instanceof ApiError
          ? err.message
          : "Sign in to submit a personalised product order."
      );
    } finally {
      setBusy(false);
    }
  }

  async function handleApprove(orderId: string) {
    try {
      const updated = await approvePersonalisedDesign(orderId);
      setOrders((prev) => prev.map((o) => (o.id === orderId ? updated : o)));
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not approve design.");
    }
  }

  async function handleRevision(orderId: string, notes: string) {
    try {
      const updated = await requestPersonalisedRevision(orderId, notes);
      setOrders((prev) => prev.map((o) => (o.id === orderId ? updated : o)));
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not request revision.");
    }
  }

  async function handleReference(event: React.FormEvent<HTMLFormElement>, orderId: string) {
    event.preventDefault();
    const form = event.currentTarget;
    const input = new FormData(form);
    const file = input.get("reference");
    if (!(file instanceof File) || file.size === 0) return;
    setAssetsBusy(orderId);
    setError("");
    setMessage("");
    try {
      const asset = await uploadPersonalisedReference(orderId, file, String(input.get("role")));
      setOrders((current) => current.map((order) => order.id === orderId
        ? { ...order, assets: [...order.assets, asset] } : order));
      form.reset();
      setMessage("Reference uploaded.");
    } catch (error) {
      setError(error instanceof ApiError ? error.message : "The reference could not be uploaded.");
    } finally {
      setAssetsBusy(null);
    }
  }

  async function downloadAsset(assetId: string) {
    try {
      window.location.assign(await getPersonalisedAssetLink(assetId));
    } catch (error) {
      setError(error instanceof ApiError ? error.message : "The protected download could not be opened.");
    }
  }

  return (
    <AccountShell menu={signedIn === true} className="space-y-8">
      <PageHeader
        title="Personalised 3D Printed Products"
        text="Statues, busts, keychains, nameplates, gifts and home décor with your own text or photo. You see a preview and approve it before we print."
      />

      {error && <Alert>{error}</Alert>}
      {message && <Alert tone="success">{message}</Alert>}

      {notOffered ? (
        <EmptyState
          icon={icons.personalised}
          title="Find our personalised gifts in the shop"
          text="Name plates, bookmarks and more. For your own idea, ask us for a quote."
        >
          <Link href="/categories/personalised-gifts" className={buttonVariants()}>See personalised gifts</Link>
          <Link href="/custom-print" className={buttonVariants({ variant: "outline" })}>Ask for a quote</Link>
        </EmptyState>
      ) : typesFailed ? (
        <ErrorState title="The products could not be loaded" onRetry={() => window.location.reload()} />
      ) : (
        <form onSubmit={handleSubmit}>
          <Card className="space-y-4">
            <h2 className="text-xl font-bold">Start a personalised order</h2>
            {signedIn === false && <Alert tone="info"><Link href="/login?next=/personalised">Sign in</Link> first, so that you can see the preview of your design.</Alert>}
            <Field label="Product Type">
              <Select id="ptype" value={selectedCode} onChange={(e) => { setSelectedCode(e.target.value); setOptionValues({}); }}>
                {types.map((t) => <option key={t.id} value={t.code}>{t.name}</option>)}
              </Select>
            </Field>
            {selectedType?.description && <p className="text-sm text-muted-foreground">{selectedType.description}</p>}

            {!!selectedType?.option_schema.length && (
              <div className="grid gap-4 sm:grid-cols-2">
                {selectedType.option_schema.map((field) => (
                  <Field key={field.key} label={field.label}>
                    <Input
                      id={`opt-${field.key}`} required={field.required} value={optionValues[field.key] ?? ""}
                      onChange={(e) => setOptionValues({ ...optionValues, [field.key]: e.target.value })}
                    />
                  </Field>
                ))}
              </div>
            )}

            <Field label="Design instructions" hint="The text to engrave, the pose, or a gift message.">
              <Textarea id="custom-text" rows={3} value={customText} onChange={(e) => setCustomText(e.target.value)} />
            </Field>

            <Button type="submit" size="lg" loading={busy} disabled={!selectedCode}>
              {busy ? "Submitting…" : "Submit Personalised Order"}
            </Button>
          </Card>
        </form>
      )}

      <section aria-labelledby="design-reviews" className="space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-x-4 gap-y-2">
          <h2 id="design-reviews" className="text-2xl font-bold">Your designs</h2>
          {live && <LiveNote />}
        </div>
        {signedIn === false && !orders.length ? <SignInNeeded what="see your designs" heading="h3" />
          : ordersState === "failed" && !orders.length ? <ErrorState title="Your designs could not be loaded" heading="h3" onRetry={() => window.location.reload()} />
            : ordersState === "ready" && !orders.length && <EmptyState icon={icons.personalised} title="No designs yet" heading="h3" text="Your order and its preview will appear here." />}
        {orders.map((order) => (
          <div key={order.id} role="group" aria-label={`Personalised order ${order.order_number}`} className="space-y-4 rounded-lg border border-border bg-surface p-4 sm:p-6">
            <div aria-live="polite"><StatusBadge status={order.status} /></div>
            <div className="flex items-center gap-4">
              <Picture icon={icons.personalised} />
              <div className="min-w-0">
                <h3 className="text-lg font-bold">{order.product_type_name}</h3>
                <p className="break-all text-sm text-muted-foreground">{order.order_number}</p>
              </div>
            </div>
            {order.custom_text && <p className="whitespace-pre-wrap break-words text-muted-foreground">{order.custom_text}</p>}

            {!!order.assets.length && (
              <ul className="flex flex-wrap gap-x-6">
                {order.assets.map((asset) => (
                  <li key={asset.id} className="min-w-0">
                    <button type="button" className="inline-flex min-h-11 items-center gap-2 text-left text-sm font-semibold text-primary hover:underline" onClick={() => void downloadAsset(asset.id)}>
                      <icons.download size={16} className="shrink-0" aria-hidden="true" />
                      <span className="break-all">{asset.role === "staff_preview" ? "Download design preview" : "Download reference"} · {asset.original_name}</span>
                    </button>
                  </li>
                ))}
              </ul>
            )}

            {order.status === "preview_uploaded" && (
              <div className="space-y-4 border-t border-border pt-4">
                <p className="font-semibold">Is this design right for you?</p>
                <Button type="button" onClick={() => handleApprove(order.id)}>Approve Design</Button>
                <form className="flex flex-col gap-3 sm:flex-row sm:items-end" onSubmit={(event) => {
                  event.preventDefault();
                  const notes = String(new FormData(event.currentTarget).get("notes") || "").trim();
                  if (notes) void handleRevision(order.id, notes);
                }}>
                  <Field label="Revision instructions" className="flex-1">
                    <Input name="notes" required maxLength={2000} placeholder="What should we change?" />
                  </Field>
                  <Button variant="outline" type="submit">Request Revision</Button>
                </form>
              </div>
            )}

            {["submitted", "revision_requested"].includes(order.status) && (
              <form className="grid gap-4 border-t border-border pt-4 sm:grid-cols-[minmax(0,1fr)_10rem_auto] sm:items-end" onSubmit={(event) => void handleReference(event, order.id)}>
                <Field label="Reference image">
                  <Input name="reference" type="file" accept="image/jpeg,image/png,image/webp" required className={fileInput} />
                </Field>
                <Field label="Reference type">
                  <Select name="role"><option value="customer_photo">Photo</option><option value="customer_logo">Logo</option></Select>
                </Field>
                <Button type="submit" variant="outline" loading={assetsBusy === order.id}>
                  {assetsBusy === order.id ? "Uploading…" : "Upload reference"}
                </Button>
              </form>
            )}
          </div>
        ))}
      </section>
    </AccountShell>
  );
}
