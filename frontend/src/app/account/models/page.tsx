"use client";

import Link from "next/link";
import { useState } from "react";
import { AccountCollection, recordList } from "@/components/storefront/AccountCollection";
import { Alert } from "@/components/ui/alert";
import { StatusBadge } from "@/components/ui/badge";
import { Button, buttonVariants } from "@/components/ui/button";
import { icons } from "@/components/ui/icons";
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
    <AccountCollection<ModelFileDto>
      title="Uploaded models" path="/printing/files/" icon={icons.model} what="see your 3D files" empty="No uploaded models yet."
      action={<Link href="/custom-print" className={buttonVariants()}>Upload a model</Link>}
    >
      {(items) => (
        <>
          {error && <Alert>{error}</Alert>}
          <ul className={recordList}>
            {items.map((item) => (
              <li key={item.id} className="flex flex-wrap items-center justify-between gap-4 py-5">
                <div className="min-w-0 space-y-2">
                  <p className="break-words font-semibold">{item.original_name}</p>
                  <StatusBadge status={item.status} />
                </div>
                {["uploaded", "manual_review_only"].includes(item.status) && (
                  <Button variant="outline" onClick={() => void download(item.id)}>
                    <icons.download size={16} aria-hidden="true" /> Download model
                  </Button>
                )}
              </li>
            ))}
          </ul>
        </>
      )}
    </AccountCollection>
  );
}
