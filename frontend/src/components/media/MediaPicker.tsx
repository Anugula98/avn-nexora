"use client";

import { useState } from "react";
import { MediaLibrary } from "@/components/media/MediaLibrary";
import { type MediaAsset } from "@/services/media";

interface MediaPickerProps {
  onPick: (asset: MediaAsset) => void;
}

export function MediaPicker({ onPick }: MediaPickerProps) {
  const [selected, setSelected] = useState<MediaAsset | null>(null);

  return (
    <div className="space-y-3">
      <MediaLibrary
        onSelectAsset={(asset) => {
          setSelected(asset);
          onPick(asset);
        }}
      />
      {selected ? (
        <p className="text-xs text-emerald-700">
          Selected asset: <span className="font-mono font-semibold">{selected.asset_code}</span>
        </p>
      ) : null}
    </div>
  );
}
