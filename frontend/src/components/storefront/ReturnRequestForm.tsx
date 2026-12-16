"use client";

import Link from "next/link";
import { useState, type FormEvent } from "react";
import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Field } from "@/components/ui/field";
import { icons } from "@/components/ui/icons";
import { Input } from "@/components/ui/input";
import { Textarea } from "@/components/ui/textarea";
import { apiRequest } from "@/services/api";

export type OrderLine = {
  id: number;
  /** Null for custom prints, which have no catalogue variant. */
  variant_id: number | null;
  name: string;
  variant_title: string;
  quantity: number;
};

const MAX_PHOTOS = 5;
const MAX_PHOTO_BYTES = 10 * 1024 * 1024;

/** Upload one after another; returns why the first refused photo failed, or "". */
async function uploadPhotos(returnId: number, photos: File[]) {
  for (const photo of photos) {
    const body = new FormData();
    body.set("file", photo);
    try {
      await apiRequest(`/returns/${returnId}/photos/`, { method: "POST", body });
    } catch (failure) {
      return `${photo.name}: ${failure instanceof Error ? failure.message : "the upload failed."}`;
    }
  }
  return "";
}

export function ReturnRequestForm({ order, lines: ordered }: { order: number; lines: OrderLine[] }) {
  // The returns API identifies an item by its variant, so custom prints cannot be returned online.
  const lines = ordered.filter((line) => line.variant_id !== null);
  const [busy, setBusy] = useState(false);
  const [status, setStatus] = useState("");
  const [error, setError] = useState("");

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const items = lines.flatMap((line) => {
      const quantity = Number(form.get(`qty-${line.id}`));
      return quantity > 0 ? [{ variant_id: line.variant_id, quantity }] : [];
    });
    if (!items.length) {
      setError("Choose at least one item to return.");
      return;
    }
    const photos = [...((event.currentTarget.elements.namedItem("photos") as HTMLInputElement).files ?? [])];
    if (photos.length > MAX_PHOTOS || photos.some((photo) => photo.size > MAX_PHOTO_BYTES)) {
      setError(`Choose at most ${MAX_PHOTOS} photos of up to 10 MB each.`);
      return;
    }
    setBusy(true);
    setError("");
    try {
      const result = await apiRequest<{ id: number }>("/returns/", {
        method: "POST",
        body: JSON.stringify({ order_id: order, items, reason: String(form.get("reason")).trim() }),
      });
      const problem = await uploadPhotos(result.id, photos);
      setStatus(
        `Return request #${result.id} was submitted for review.` +
          (problem && ` Not every photo could be added (${problem}) You can send them through Support.`),
      );
    } catch (failure) {
      setError(failure instanceof Error ? failure.message : "The return request could not be submitted.");
    } finally {
      setBusy(false);
    }
  }

  if (!lines.length) {
    return (
      <p className="w-full text-sm text-muted-foreground">
        Custom prints cannot be returned online. <Link href="/support" className="font-semibold text-primary underline">Contact support</Link> if something is wrong.
      </p>
    );
  }

  return (
    <details className="group w-full">
      <summary className="inline-flex min-h-11 cursor-pointer list-none items-center gap-2 text-sm font-semibold text-primary [&::-webkit-details-marker]:hidden">
        <icons.returns size={16} aria-hidden="true" /> Request a return
        <icons.down size={16} className="transition-transform group-open:rotate-180" aria-hidden="true" />
      </summary>
      {status ? <Alert tone="success" className="mt-3">{status}</Alert> : (
        <form onSubmit={submit} className="mt-3 max-w-xl space-y-4">
          <fieldset className="space-y-3">
            <legend className="mb-2 text-sm font-semibold">Quantities to return</legend>
            {lines.map((line) => (
              <label key={line.id} className="flex items-center justify-between gap-4 text-sm">
                <span className="min-w-0">{line.name} · {line.variant_title}</span>
                <Input type="number" inputMode="numeric" name={`qty-${line.id}`} min={0} max={line.quantity} defaultValue={0} className="w-20 shrink-0" />
              </label>
            ))}
          </fieldset>
          <Field label="Reason"><Textarea name="reason" required maxLength={255} /></Field>
          <Field label="Photos of the problem (optional)" hint={`Up to ${MAX_PHOTOS} photos, 10 MB each. Only you and our staff can see them.`}>
            <Input name="photos" type="file" multiple accept="image/png,image/jpeg,image/webp" className="h-auto min-h-11 text-sm file:mr-3 file:rounded-md file:border-0 file:bg-muted file:px-3 file:py-1.5 file:font-semibold file:text-foreground" />
          </Field>
          {error && <Alert>{error}</Alert>}
          <Button type="submit" loading={busy}>{busy ? "Submitting…" : "Submit return request"}</Button>
        </form>
      )}
    </details>
  );
}
