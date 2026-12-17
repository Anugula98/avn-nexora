"use client";

import Link from "next/link";
import { useState } from "react";
import { AccountCollection } from "@/components/account/AccountCollection";
import { Picture } from "@/components/account/Picture";
import { RecordCard } from "@/components/account/RecordCard";
import { Alert } from "@/components/ui/alert";
import { StatusBadge } from "@/components/ui/badge";
import { Button, buttonVariants } from "@/components/ui/button";
import { icons } from "@/components/ui/icons";
import { getModelDownloadUrl, type ModelFileDto } from "@/services/printing";

const fileSize = (bytes: number) => (bytes < 1024 * 1024 ? `${Math.max(1, Math.round(bytes / 1024))} KB` : `${(bytes / 1024 / 1024).toFixed(1)} MB`);

export default function AccountModelsPage() {
  const [failed, setFailed] = useState<{ id: string; message: string }>();
  async function download(id: string) {
    setFailed(undefined);
    try {
      window.location.assign(await getModelDownloadUrl(id));
    } catch (failure) {
      setFailed({ id, message: failure instanceof Error ? failure.message : "The model could not be downloaded." });
    }
  }

  return (
    <AccountCollection<ModelFileDto>
      title="Uploaded models" path="/printing/files/" icon={icons.model} what="see your 3D files"
      empty="No uploaded models yet." emptyText="Upload a 3D file to get a price for printing it."
      action={<Link href="/custom-print" className={buttonVariants()}>Upload a model</Link>}
    >
      {(item) => (
        <RecordCard
          key={item.id} label={item.original_name} title={item.original_name}
          status={<StatusBadge status={item.status} />} date={item.created_at} picture={<Picture icon={icons.model} />}
          action={["uploaded", "manual_review_only"].includes(item.status) && (
            <Button variant="outline" onClick={() => void download(item.id)}>
              <icons.download size={16} aria-hidden="true" /> Download model
            </Button>
          )}
        >
          <p className="text-sm text-muted-foreground">{item.format.toUpperCase()} file · {fileSize(item.size_bytes)}</p>
          {item.rejection_reason && <p className="break-words text-sm">{item.rejection_reason}</p>}
          {failed?.id === item.id && <Alert>{failed.message}</Alert>}
        </RecordCard>
      )}
    </AccountCollection>
  );
}
