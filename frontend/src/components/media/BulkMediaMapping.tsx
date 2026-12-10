"use client";

import { useState, type FormEvent } from "react";
import { mediaApi } from "@/services/media";

export function BulkMediaMapping() {
  const [variantId, setVariantId] = useState("");
  const [assetId, setAssetId] = useState("");
  const [mediaRole, setMediaRole] = useState("primary");
  const [isPrimary, setIsPrimary] = useState(true);
  const [status, setStatus] = useState<string | null>(null);

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    setStatus(null);
    try {
      await mediaApi.mapVariantMedia({
        variant: Number(variantId),
        media_asset: Number(assetId),
        media_role: mediaRole,
        is_primary: isPrimary,
      });
      setStatus("Variant media mapping saved.");
    } catch (err: unknown) {
      setStatus(err instanceof Error ? err.message : "Mapping failed.");
    }
  }

  return (
    <form
      onSubmit={handleSubmit}
      className="space-y-3 rounded-xl border border-slate-200 bg-white p-5"
    >
      <h3 className="text-base font-semibold text-slate-900">Variant Media Mapping</h3>
      <div className="grid gap-3 sm:grid-cols-3">
        <input
          required
          type="number"
          value={variantId}
          onChange={(e) => setVariantId(e.target.value)}
          placeholder="Variant ID"
          className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
        />
        <input
          required
          type="number"
          value={assetId}
          onChange={(e) => setAssetId(e.target.value)}
          placeholder="Media Asset ID"
          className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
        />
        <select
          value={mediaRole}
          onChange={(e) => setMediaRole(e.target.value)}
          className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
        >
          <option value="primary">Primary</option>
          <option value="gallery">Gallery</option>
          <option value="colour_swatch">Colour Swatch</option>
          <option value="front_view">Front View</option>
          <option value="rear_view">Rear View</option>
          <option value="side_view">Side View</option>
        </select>
      </div>
      <label className="flex items-center gap-2 text-xs text-slate-700">
        <input
          type="checkbox"
          checked={isPrimary}
          onChange={(e) => setIsPrimary(e.target.checked)}
        />
        Set as primary variant image
      </label>
      <button
        type="submit"
        className="rounded-lg bg-slate-900 px-4 py-2 text-sm font-medium text-white"
      >
        Save Mapping
      </button>
      {status ? <p className="text-xs text-slate-600">{status}</p> : null}
    </form>
  );
}
