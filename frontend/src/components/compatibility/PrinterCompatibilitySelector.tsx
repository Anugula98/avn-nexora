import React from "react";
import { CompatibilityChecker } from "./CompatibilityChecker";

export function PrinterCompatibilitySelector({
  productSlug,
  printers,
}: {
  productSlug: string;
  printers: { slug: string; name: string }[];
}) {
  if (!printers.length) return null;
  return (
    <section className="border-t border-border pt-6">
      <CompatibilityChecker
        sourceSlug={productSlug}
        targetOptions={printers}
        label="Check Compatibility With Your 3D Printer"
      />
    </section>
  );
}
