"use client";

import { CloudinaryImage } from "@/components/media/CloudinaryImage";

interface BrandLogoProps {
  name: string;
  logoUrl?: string | null;
  className?: string;
}

export function BrandLogo({ name, logoUrl, className = "h-12 w-12" }: BrandLogoProps) {
  if (!logoUrl) {
    return (
      <span
        className={`inline-flex items-center justify-center rounded-lg border border-slate-200 bg-slate-50 px-2 text-xs font-semibold text-slate-700 ${className}`}
      >
        {name}
      </span>
    );
  }
  return (
    <CloudinaryImage
      src={logoUrl}
      alt={`${name} logo`}
      width={256}
      height={256}
      className={`object-contain ${className}`}
    />
  );
}
