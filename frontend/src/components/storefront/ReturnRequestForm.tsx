"use client";

import Link from "next/link";
import { useId, useState, type FormEvent } from "react";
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
  const id = useId();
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
      <p className="w-full border-t border-border pt-3 text-sm text-muted-foreground">
        Custom prints cannot be returned online. <Link href="/support" className="font-semibold text-primary underline">Contact support</Link> if something is wrong.
      </p>
    );
  }

  return (
    <details className="w-full border-t border-border pt-3">
      <summary className="cursor-pointer text-sm font-semibold text-primary">Request a return</summary>
      {status ? <p role="status" className="mt-3 text-sm">{status}</p> : (
        <form onSubmit={submit} className="mt-3 grid max-w-lg gap-3 text-sm">
          <fieldset className="space-y-2">
            <legend className="mb-1 font-semibold">Quantities to return</legend>
            {lines.map((line) => (
              <label key={line.id} className="flex flex-wrap items-center justify-between gap-2">
                {line.name} · {line.variant_title}
                <input type="number" inputMode="numeric" name={`qty-${line.id}`} min={0} max={line.quantity}
                  defaultValue={0} className="w-20 rounded border border-border bg-background px-2 py-1.5" />
              </label>
            ))}
          </fieldset>
          <label htmlFor={id} className="font-semibold">Reason</label>
          <textarea id={id} name="reason" required maxLength={255} rows={3} className="rounded border border-border bg-background p-2" />
          <label htmlFor={`${id}-photos`} className="font-semibold">Photos of the problem (optional)</label>
          <input id={`${id}-photos`} name="photos" type="file" multiple accept="image/png,image/jpeg,image/webp"
            aria-describedby={`${id}-photos-help`} className="rounded border border-border bg-background p-2" />
          <p id={`${id}-photos-help`} className="text-muted-foreground">Up to {MAX_PHOTOS} photos, 10 MB each. Only you and our staff can see them.</p>
          {error && <p role="alert">{error}</p>}
          <button type="submit" className="store-button justify-self-start" disabled={busy}>{busy ? "Submitting…" : "Submit return request"}</button>
        </form>
      )}
    </details>
  );
}
