"use client";

import { useState, type ChangeEvent } from "react";
import { mediaApi, type MediaAsset } from "@/services/media";

interface MediaUploadProps {
  folderPath?: string;
  onUploaded?: (asset: MediaAsset) => void;
}

export function MediaUpload({
  folderPath = "avn-nexora/products/",
  onUploaded,
}: MediaUploadProps) {
  const [statusMessage, setStatusMessage] = useState<string | null>(null);
  const [uploading, setUploading] = useState(false);

  async function handleFileChange(e: ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0];
    if (!file) return;
    setUploading(true);
    setStatusMessage("Requesting signed upload parameters...");
    try {
      const signed = await mediaApi.requestSignedUpload({ folder_path: folderPath });
      const formData = new FormData();
      formData.append("file", file);
      formData.append("api_key", signed.api_key);
      formData.append("timestamp", String(signed.timestamp));
      formData.append("signature", signed.signature);
      formData.append("folder", signed.folder);

      const uploadResp = await fetch(
        `https://api.cloudinary.com/v1_1/${signed.cloud_name}/${signed.resource_type}/upload`,
        { method: "POST", body: formData }
      );
      if (!uploadResp.ok) {
        throw new Error("Cloudinary upload failed.");
      }
      const data = (await uploadResp.json()) as {
        asset_id?: string;
        public_id: string;
        secure_url: string;
      };
      const asset = await mediaApi.registerAsset({
        asset_code: data.public_id.replace(/[^a-zA-Z0-9_-]+/g, "-").slice(0, 96),
        name: file.name,
        public_id: data.public_id,
        secure_url: data.secure_url,
        cloudinary_asset_id: data.asset_id || null,
      });
      setStatusMessage(`Uploaded and registered ${asset.asset_code}.`);
      onUploaded?.(asset);
    } catch (err: unknown) {
      setStatusMessage(err instanceof Error ? err.message : "Upload failed.");
    } finally {
      setUploading(false);
    }
  }

  return (
    <div className="space-y-2 rounded-xl border border-slate-200 bg-white p-4">
      <label className="block text-sm font-medium text-slate-900">
        Signed Cloudinary Upload ({folderPath})
      </label>
      <input
        type="file"
        disabled={uploading}
        onChange={handleFileChange}
        className="block w-full text-xs text-slate-600"
      />
      {statusMessage ? <p className="text-xs text-slate-600">{statusMessage}</p> : null}
    </div>
  );
}
