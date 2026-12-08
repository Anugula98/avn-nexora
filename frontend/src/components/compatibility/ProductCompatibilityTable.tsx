import React from "react";
import Link from "next/link";
import type { ProductCompatibilityBundle } from "@/services/catalog";
import { CompatibilityStatus } from "./CompatibilityStatus";

export function ProductCompatibilityTable({ bundle }: { bundle: ProductCompatibilityBundle }) {
  const rows = [
    ...bundle.verified_compatible,
    ...bundle.rule_candidates,
    ...bundle.incompatible,
  ];
  if (!rows.length) return null;

  return (
    <section className="space-y-3 border-t border-border pt-6">
      <div>
        <h2 className="text-xl font-bold">Compatibility Matrix</h2>
        <p className="text-xs text-muted-foreground">
          Verified matches are backed by manufacturer or lab verification; rule-based candidates are
          informational until verified.
        </p>
      </div>
      <div className="overflow-x-auto rounded-lg border border-border">
        <table className="w-full text-left text-sm">
          <thead>
            <tr className="border-b border-border bg-muted">
              <th className="p-3 font-semibold">Product</th>
              <th className="p-3 font-semibold">Relationship</th>
              <th className="p-3 font-semibold">Status</th>
              <th className="p-3 font-semibold">Verification / Notes</th>
            </tr>
          </thead>
          <tbody>
            {rows.map((row) => (
              <tr
                key={`${row.id}-${row.relationship}-${row.basis}`}
                className="border-b border-border last:border-b-0"
              >
                <td className="p-3 font-medium">
                  <Link href={`/products/${row.slug}`} className="text-primary hover:underline">
                    {row.name}
                  </Link>
                  <span className="block text-xs text-muted-foreground">{row.brand_name}</span>
                </td>
                <td className="p-3 text-xs uppercase tracking-wide text-muted-foreground">
                  {row.relationship.replace(/_/g, " ")}
                </td>
                <td className="p-3">
                  <CompatibilityStatus
                    status={row.compatibility_status}
                    isVerified={row.is_verified}
                    source={row.verification_source}
                  />
                </td>
                <td className="p-3 text-xs text-muted-foreground">
                  {row.verification_source || row.notes || "—"}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  );
}
