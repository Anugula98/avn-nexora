"use client";

import { CloudinaryImage } from "@/components/media/CloudinaryImage";

interface CategoryBannerProps {
  title: string;
  subtitle?: string;
  imageUrl?: string | null;
}

export function CategoryBanner({ title, subtitle, imageUrl }: CategoryBannerProps) {
  return (
    <div className="relative overflow-hidden rounded-2xl border border-slate-200 bg-slate-900 text-white">
      {imageUrl ? (
        <CloudinaryImage
          src={imageUrl}
          alt={title}
          width={1920}
          height={600}
          priority
          className="h-48 w-full object-cover opacity-60 sm:h-64"
        />
      ) : null}
      <div className="p-6 sm:p-8">
        <h1 className="text-2xl font-bold">{title}</h1>
        {subtitle ? <p className="mt-1 text-sm text-slate-200">{subtitle}</p> : null}
      </div>
    </div>
  );
}
