"use client";

import React, { useEffect, useState } from "react";
import { Button } from "@/components/ui/button";
import { Card, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { ApiError, apiRequest } from "@/services/api";
import { AccessDenied, accessDeniedStatus, type DeniedStatus } from "@/components/layout/AccessDenied";
import { adminImportCsv } from "@/services/catalog";

const CATALOG_CSV_TEMPLATE = [
  "product_slug,product_name,product_type,brand,category,sku,variant_title,price_inr,mrp_inr,gst_rate,hsn_code,colour,material,image_url,warranty_months,is_featured",
  "bambu-lab-p1s,Bambu Lab P1S 3D Printer,printer,Bambu Lab,3D Printers,BL-P1S-STD,Standard 256mm,64999.00,72999.00,18.00,8477,,,,12,true",
  "esun-pla-plus-1kg,eSUN PLA+ 1.75mm 1kg,filament,eSUN,Filaments,ESUN-PLA-BLK,1kg Black,1499.00,1799.00,18.00,3916,Black,PLA+,,0,false",
  "esun-pla-plus-1kg,eSUN PLA+ 1.75mm 1kg,filament,eSUN,Filaments,ESUN-PLA-WHT,1kg White,1499.00,1799.00,18.00,3916,White,PLA+,,0,false",
  "hardened-nozzle-04,Hardened Steel Nozzle 0.4mm,spare_part,Bambu Lab,Spare Parts,BL-NOZ-04,0.4mm,1299.00,,18.00,8477,,Hardened Steel,,6,false",
].join("\n");

export default function AdminProductsPage() {
  const [csvText, setCsvText] = useState("");
  const [result, setResult] = useState<{ imported: number; errors: { row: number; error: string }[] } | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [access, setAccess] = useState<"checking" | "granted" | DeniedStatus>("checking");

  useEffect(() => {
    // The page loads no data, so ask the backend once whether this user may manage products.
    let active = true;
    apiRequest("/admin/catalog/products/").then(
      () => { if (active) setAccess("granted"); },
      (err) => { if (active) setAccess(accessDeniedStatus(err) ?? "granted"); },
    );
    return () => { active = false; };
  }, []);

  function handleDownloadTemplate() {
    const blob = new Blob([CATALOG_CSV_TEMPLATE + "\n"], { type: "text/csv;charset=utf-8;" });
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = "avn_nexora_catalog_template.csv";
    document.body.appendChild(link);
    link.click();
    link.remove();
    URL.revokeObjectURL(url);
  }

  async function handleImport(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    setResult(null);
    try {
      setResult(await adminImportCsv(csvText));
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "CSV import failed.");
    }
  }

  if (access === 401 || access === 403) {
    return <AccessDenied title="Product Management Cockpit" status={access} />;
  }
  if (access === "checking") {
    return <p role="status" className="py-4 text-sm text-muted-foreground">Checking access…</p>;
  }

  return (
    <div className="space-y-6 py-4">
      <h1 className="text-3xl font-bold">Product Management Cockpit</h1>
      <Card>
        <CardHeader>
          <CardTitle>Bulk CSV Import</CardTitle>
          <CardDescription>
            Columns: product_slug, product_name, product_type (printer | scanner | filament | resin | accessory | spare_part), brand, category, sku, variant_title, price_inr, mrp_inr, gst_rate, hsn_code, colour, material, image_url, warranty_months, is_featured
          </CardDescription>
        </CardHeader>
        <form onSubmit={handleImport} className="space-y-4">
          <textarea
            rows={6}
            value={csvText}
            onChange={(e) => setCsvText(e.target.value)}
            className="w-full rounded-md border border-border bg-surface p-3 font-mono text-xs text-foreground"
            placeholder="Paste CSV rows here..."
          />
          <div className="flex flex-wrap gap-2">
            <Button type="submit">Import CSV</Button>
            <Button type="button" variant="outline" onClick={handleDownloadTemplate}>
              Download CSV Template
            </Button>
            <Button type="button" variant="ghost" onClick={() => setCsvText(CATALOG_CSV_TEMPLATE)}>
              Load Sample CSV
            </Button>
          </div>
        </form>
        {error && (
          <div role="alert" className="mt-4 rounded border border-red-500/40 bg-red-500/10 p-3 text-sm text-red-700 dark:text-red-300">
            {error}
          </div>
        )}
        {result && (
          <div className="mt-4 space-y-2 text-sm">
            <p className="font-semibold text-primary">Imported rows: {result.imported}</p>
            {result.errors.map((err, i) => (
              <p key={i} className="text-red-700 dark:text-red-300">
                Row {err.row}: {err.error}
              </p>
            ))}
          </div>
        )}
      </Card>
    </div>
  );
}
