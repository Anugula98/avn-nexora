import Link from "next/link";
import { statusLabel } from "@/components/ui/badge";
import { Table } from "@/components/ui/table";
import type { ProductCompatibilityBundle } from "@/services/catalog";
import { CompatibilityStatus } from "./CompatibilityStatus";

export function ProductCompatibilityTable({ bundle }: { bundle: ProductCompatibilityBundle }) {
  const rows = [...bundle.verified_compatible, ...bundle.rule_candidates, ...bundle.incompatible];
  if (!rows.length) return null;

  return (
    <section className="space-y-5 border-t border-border pt-8">
      <div>
        <h2 className="text-2xl font-bold">Compatibility</h2>
        <p className="mt-1 max-w-prose text-muted-foreground">
          Verified matches were confirmed by the manufacturer or in a lab. The others follow from the
          specifications and have not been tested.
        </p>
      </div>
      <Table label="Compatibility" className="min-w-[40rem]">
        <thead>
          <tr>
            <th scope="col">Product</th><th scope="col">Type</th><th scope="col">Result</th><th scope="col">Notes</th>
          </tr>
        </thead>
        <tbody>
          {rows.map((row) => (
            <tr key={`${row.id}-${row.relationship}-${row.basis}`}>
              <td>
                <Link href={`/products/${row.slug}`} className="font-semibold text-primary hover:underline">{row.name}</Link>
                <span className="block text-muted-foreground">{row.brand_name}</span>
              </td>
              <td>{statusLabel(row.relationship)}</td>
              <td><CompatibilityStatus status={row.compatibility_status} isVerified={row.is_verified} source={row.verification_source} /></td>
              <td className="text-muted-foreground">{row.verification_source || row.notes || "—"}</td>
            </tr>
          ))}
        </tbody>
      </Table>
    </section>
  );
}
