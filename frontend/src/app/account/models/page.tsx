"use client";

import Link from "next/link";
import { useState } from "react";
import { AccountCollection } from "@/components/storefront/AccountCollection";
import { getModelDownloadUrl, type ModelFileDto } from "@/services/printing";

export default function AccountModelsPage() {
  const [error, setError] = useState("");
  async function download(id: string) {
    setError("");
    try {
      window.location.assign(await getModelDownloadUrl(id));
    } catch (failure) {
      setError(failure instanceof Error ? failure.message : "The model could not be downloaded.");
    }
  }

  return (
    <AccountCollection<ModelFileDto> title="Uploaded models" path="/printing/files/" empty="No uploaded models yet.">
      {(items) => (
        <>
          <Link href="/custom-print" className="store-button">Upload another model</Link>
          {error && <p role="alert">{error}</p>}
          <ul className="divide-y divide-border rounded-md border border-border bg-surface px-4">
            {items.map((item) => (
              <li key={item.id} className="flex flex-wrap items-center justify-between gap-3 py-4">
                <div className="min-w-0">
                  <p className="break-words font-semibold">{item.original_name}</p>
                  <p className="text-sm capitalize text-muted-foreground">{item.status.replaceAll("_", " ")}</p>
                </div>
                {["uploaded", "manual_review_only"].includes(item.status) && (
                  <button type="button" className="store-button store-button-secondary" onClick={() => void download(item.id)}>Download model</button>
                )}
              </li>
            ))}
          </ul>
        </>
      )}
    </AccountCollection>
  );
}
