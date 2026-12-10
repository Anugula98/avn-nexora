"use client";

import { useEffect, useState } from "react";
import { CloudinaryImage } from "@/components/media/CloudinaryImage";
import { mediaApi, type MediaAsset, type MediaFolder } from "@/services/media";

interface MediaLibraryProps {
  onSelectAsset?: (asset: MediaAsset) => void;
}

export function MediaLibrary({ onSelectAsset }: MediaLibraryProps) {
  const [folders, setFolders] = useState<MediaFolder[]>([]);
  const [assets, setAssets] = useState<MediaAsset[]>([]);
  const [selectedFolder, setSelectedFolder] = useState<string>("");
  const [query, setQuery] = useState<string>("");
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    mediaApi
      .listFolders()
      .then(setFolders)
      .catch((err: unknown) => {
        setError(err instanceof Error ? err.message : "Failed to load media folders.");
      });
  }, []);

  useEffect(() => {
    mediaApi
      .listAssets({ folder: selectedFolder || undefined, q: query || undefined })
      .then(setAssets)
      .catch((err: unknown) => {
        setError(err instanceof Error ? err.message : "Failed to load media assets.");
      });
  }, [selectedFolder, query]);

  if (error) return <div className="rounded bg-rose-50 p-3 text-sm text-rose-700">{error}</div>;

  return (
    <div className="space-y-4 rounded-xl border border-slate-200 bg-white p-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h2 className="text-lg font-semibold text-slate-900">Cloudinary Media Library</h2>
        <div className="flex gap-2">
          <select
            value={selectedFolder}
            onChange={(e) => setSelectedFolder(e.target.value)}
            className="rounded-lg border border-slate-300 px-3 py-1.5 text-xs"
          >
            <option value="">All Folders</option>
            {folders.map((f) => (
              <option key={f.id} value={f.code}>
                {f.folder_path}
              </option>
            ))}
          </select>
          <input
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Search assets..."
            className="rounded-lg border border-slate-300 px-3 py-1.5 text-xs"
          />
        </div>
      </div>

      <div className="grid grid-cols-2 gap-3 sm:grid-cols-4 md:grid-cols-6">
        {assets.map((asset) => (
          <button
            key={asset.id}
            type="button"
            onClick={() => onSelectAsset?.(asset)}
            className="overflow-hidden rounded-lg border border-slate-200 p-2 text-left hover:border-slate-400"
          >
            <div className="aspect-square overflow-hidden rounded bg-slate-50">
              <CloudinaryImage
                src={asset.secure_url}
                alt={asset.alt_text || asset.name}
                width={200}
                height={200}
                className="h-full w-full object-cover"
              />
            </div>
            <p className="mt-1.5 truncate text-xs font-medium text-slate-800">{asset.name}</p>
            <p className="truncate font-mono text-[10px] text-slate-500">{asset.asset_code}</p>
          </button>
        ))}
      </div>
    </div>
  );
}
