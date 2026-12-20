"use client";

import React, { useEffect, useRef, useState } from "react";
import Link from "next/link";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { AccessDenied, accessDeniedStatus, type DeniedStatus } from "@/components/layout/AccessDenied";
import { ApiError } from "@/services/api";
import {
  assignBarcode,
  createLabelJob,
  listLabelJobs,
  listLabelTemplates,
  lookupBarcode,
  printLabelJob,
  type LabelDpi,
  type LabelOutput,
  reprintLabelJob,
  type BarcodeLookup,
  type LabelJob,
  type LabelJobSummary,
  type LabelTemplate,
  type VariantChoice,
} from "@/services/labels";
import { downloadBlob } from "@/lib/download";
import PrintQueue from "@/components/labels/PrintQueue";
import VariantPicker from "@/components/labels/VariantPicker";

type JobLine = { variant: VariantChoice | null; copies: string };
const emptyLine = (): JobLine => ({ variant: null, copies: "1" });

const DECLARATIONS: [string, string][] = [
  ["net_quantity", "Net quantity"],
  ["manufacturer_name", "Manufacturer"],
  ["packer_name", "Packer"],
  ["country_of_origin", "Country of origin"],
  ["month_year", "Month and year"],
  ["batch_number", "Batch number"],
  ["customer_care", "Customer care"],
];

const message = (err: unknown, fallback: string) => (err instanceof ApiError ? err.message : fallback);
const box = "rounded-md border border-red-500/40 bg-red-500/10 p-3 text-sm text-red-700 dark:text-red-300";

export default function LabelPrint() {
  const [templates, setTemplates] = useState<LabelTemplate[] | null>(null);
  const [jobs, setJobs] = useState<LabelJobSummary[]>([]);
  const [denied, setDenied] = useState<DeniedStatus | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [templateCode, setTemplateCode] = useState("");
  const [items, setItems] = useState<JobLine[]>([emptyLine()]);
  const [declarations, setDeclarations] = useState<Record<string, string>>({});
  const [job, setJob] = useState<LabelJob | null>(null);
  const [reprintFor, setReprintFor] = useState<number | null>(null);
  const [reason, setReason] = useState("");
  const [scan, setScan] = useState("");
  const [found, setFound] = useState<BarcodeLookup | null>(null);
  const [assignVariant, setAssignVariant] = useState<VariantChoice | null>(null);
  const [assignValue, setAssignValue] = useState("");
  const [output, setOutput] = useState<LabelOutput>("pdf");
  const [dpi, setDpi] = useState<LabelDpi>(203);
  const idempotencyKey = useRef<string>("");

  function loadJobs() {
    return listLabelJobs().then(setJobs);
  }

  useEffect(() => {
    Promise.all([listLabelTemplates(), listLabelJobs()])
      .then(([t, j]) => {
        setTemplates(t);
        setJobs(j);
        const first = t.find((x) => x.is_published);
        if (first) setTemplateCode(first.code);
      })
      .catch((err) => {
        const status = accessDeniedStatus(err);
        if (status) setDenied(status);
        else setError(err instanceof ApiError && err.status === 404 ? "Label printing is switched off. Turn on the label_management flag to use it." : message(err, "Could not load label printing."));
      });
  }, []);

  async function createJob(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    setNotice(null);
    if (items.some((i) => !i.variant)) {
      setError("Choose a product for every line.");
      return;
    }
    // One key per attempt: if the network drops and the person tries again, no second job appears.
    if (!idempotencyKey.current) idempotencyKey.current = crypto.randomUUID();
    try {
      const made = await createLabelJob(
        {
          template_code: templateCode,
          items: items.map((i) => ({ variant_id: i.variant!.id, copies: Number(i.copies) })),
          declarations: Object.fromEntries(Object.entries(declarations).filter(([, v]) => v.trim())),
        },
        idempotencyKey.current
      );
      idempotencyKey.current = "";
      setJob(made);
      await loadJobs();
    } catch (err) {
      setError(message(err, "Could not create the job."));
    }
  }

  async function print(id: number, number: string) {
    setError(null);
    try {
      downloadBlob(await printLabelJob(id, output, dpi), `${number}.${output}`);
      setNotice(`${number} printed. A second print needs a reason.`);
      await loadJobs();
    } catch (err) {
      setError(message(err, "Could not print."));
    }
  }

  async function reprint(id: number, number: string) {
    setError(null);
    try {
      downloadBlob(await reprintLabelJob(id, reason, output, dpi), `${number}-reprint.${output}`);
      setReprintFor(null);
      setReason("");
      setNotice(`${number} reprinted and logged.`);
    } catch (err) {
      setError(message(err, "Could not reprint."));
    }
  }

  if (denied) return <AccessDenied title="Label printing" status={denied} />;

  return (
    <div className="space-y-6 py-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h1 className="text-3xl font-bold">Label printing</h1>
        {templates && (
          <span className="flex gap-4 text-sm font-semibold">
            <Link href="/admin/labels/printers" className="text-primary underline">Printers and agents</Link>
            <Link href="/admin/labels/templates" className="text-primary underline">Design templates</Link>
          </span>
        )}
      </div>
      {error && <div role="alert" className={box}>{error}</div>}
      {notice && <div role="status" className="rounded-md border border-green-600/40 bg-green-600/10 p-3 text-sm">{notice}</div>}

      {templates && (
        <>
          <Card className="p-4">
            <h2 className="mb-3 text-xl font-semibold">New print job</h2>
            <form onSubmit={createJob} className="space-y-4">
              <div className="max-w-sm">
                <Label htmlFor="j-template">Template</Label>
                <select id="j-template" required className="min-h-11 w-full rounded-md border border-input bg-surface px-2" value={templateCode} onChange={(e) => setTemplateCode(e.target.value)}>
                  {templates.filter((t) => t.is_published).map((t) => <option key={t.code} value={t.code}>{t.name} ({Number(t.width_mm)} × {Number(t.height_mm)} mm)</option>)}
                </select>
              </div>
              {items.map((it, n) => (
                <div key={n} className="grid max-w-2xl grid-cols-[1fr_8rem_auto] items-end gap-2">
                  <VariantPicker id={`j-var-${n}`} label={`Product ${n + 1}`} required value={it.variant} onChange={(v) => setItems(items.map((x, i) => (i === n ? { ...x, variant: v } : x)))} />
                  <div><Label htmlFor={`j-copies-${n}`}>Copies</Label><Input id={`j-copies-${n}`} required type="number" min={1} max={5000} value={it.copies} onChange={(e) => setItems(items.map((x, i) => (i === n ? { ...x, copies: e.target.value } : x)))} /></div>
                  {items.length > 1 && <Button type="button" variant="ghost" aria-label={`Remove product ${n + 1}`} onClick={() => setItems(items.filter((_, i) => i !== n))}>Remove</Button>}
                </div>
              ))}
              <Button type="button" variant="outline" size="sm" onClick={() => setItems([...items, emptyLine()])}>Add another product</Button>
              <fieldset className="grid gap-3 md:grid-cols-4">
                <legend className="mb-1 text-sm font-semibold">Details printed on every label (optional)</legend>
                {DECLARATIONS.map(([key, text]) => (
                  <div key={key}><Label htmlFor={`d-${key}`}>{text}</Label><Input id={`d-${key}`} value={declarations[key] ?? ""} onChange={(e) => setDeclarations({ ...declarations, [key]: e.target.value })} /></div>
                ))}
              </fieldset>
              <Button type="submit" disabled={!templateCode}>Create job</Button>
            </form>
            {job && (
              <div className="mt-4 space-y-2 rounded-md border p-3">
                <p className="font-semibold">{job.job_number}: {job.items.reduce((n, i) => n + i.copies, 0)} labels on {job.template} v{job.template_version_number}</p>
                {job.warnings.length > 0 && (
                  <ul className="rounded-md border border-amber-500/40 bg-amber-500/10 p-2 text-sm" aria-label="Warnings for this job">
                    {job.warnings.map((w) => <li key={w}>{w}</li>)}
                  </ul>
                )}
                {job.events.length === 0 && <Button onClick={() => print(job.id, job.job_number)}>Print {job.job_number}</Button>}
              </div>
            )}
          </Card>

          <Card className="overflow-x-auto p-4">
            <h2 className="mb-3 text-xl font-semibold">Recent jobs</h2>
            <div className="mb-3 flex flex-wrap items-end gap-3">
              <div>
                <Label htmlFor="out-format">Print as</Label>
                <select id="out-format" className="min-h-11 rounded-md border border-input bg-surface px-2" value={output} onChange={(e) => setOutput(e.target.value as LabelOutput)}>
                  <option value="pdf">PDF (A4 or any printer driver)</option>
                  <option value="zpl">Thermal printer (ZPL file)</option>
                </select>
              </div>
              {output === "zpl" && (
                <div>
                  <Label htmlFor="out-dpi">Printer resolution</Label>
                  <select id="out-dpi" className="min-h-11 rounded-md border border-input bg-surface px-2" value={dpi} onChange={(e) => setDpi(Number(e.target.value) as LabelDpi)}>
                    <option value={203}>203 dpi</option><option value={300}>300 dpi</option><option value={600}>600 dpi</option>
                  </select>
                </div>
              )}
            </div>
            <table className="w-full text-left text-sm">
              <caption className="sr-only">Recent label jobs</caption>
              <thead><tr><th scope="col" className="p-2">Job</th><th scope="col" className="p-2">Template</th><th scope="col" className="p-2">Labels</th><th scope="col" className="p-2">Status</th><th scope="col" className="p-2"><span className="sr-only">Actions</span></th></tr></thead>
              <tbody>
                {jobs.map((j) => (
                  <React.Fragment key={j.id}>
                    <tr className="border-t">
                      <td className="p-2">{j.job_number}</td><td className="p-2">{j.template}</td><td className="p-2">{j.labels}</td><td className="p-2">{j.status}</td>
                      <td className="p-2">
                        {j.status === "created"
                          ? <Button size="sm" onClick={() => print(j.id, j.job_number)}>Print {j.job_number}</Button>
                          : <Button size="sm" variant="outline" onClick={() => setReprintFor(reprintFor === j.id ? null : j.id)}>Reprint {j.job_number}</Button>}
                      </td>
                    </tr>
                    {reprintFor === j.id && (
                      <tr><td colSpan={5} className="p-2">
                        <form className="flex max-w-xl items-end gap-2" onSubmit={(e) => { e.preventDefault(); void reprint(j.id, j.job_number); }}>
                          <div className="flex-1"><Label htmlFor="reprint-reason">Reason for reprint</Label><Input id="reprint-reason" required minLength={5} maxLength={255} value={reason} onChange={(e) => setReason(e.target.value)} /></div>
                          <Button type="submit">Confirm reprint</Button>
                        </form>
                      </td></tr>
                    )}
                  </React.Fragment>
                ))}
                {jobs.length === 0 && <tr><td colSpan={5} className="p-2 text-muted-foreground">No jobs yet.</td></tr>}
              </tbody>
            </table>
          </Card>

          <PrintQueue jobs={jobs} onQueued={() => void loadJobs()} />

          <Card className="space-y-4 p-4">
            <h2 className="text-xl font-semibold">Barcodes</h2>
            <form className="flex max-w-md items-end gap-2" onSubmit={async (e) => { e.preventDefault(); setError(null); setFound(null); try { setFound(await lookupBarcode(scan)); } catch (err) { setError(message(err, "Lookup failed.")); } }}>
              <div className="flex-1"><Label htmlFor="b-scan">Scan or type a barcode</Label><Input id="b-scan" required value={scan} onChange={(e) => setScan(e.target.value)} /></div>
              <Button type="submit">Look up</Button>
            </form>
            {found && <p role="status" className="text-sm">{found.brand_name} {found.product_name}, {found.variant_name} (SKU {found.sku}){found.barcode_active ? "" : " · this code is retired"}</p>}
            <form className="grid max-w-3xl items-end gap-2 md:grid-cols-3" onSubmit={async (e) => { e.preventDefault(); setError(null); if (!assignVariant) { setError("Choose the product that gets the barcode."); return; } try { const r = await assignBarcode({ variant_id: assignVariant.id, ...(assignValue.trim() ? { value: assignValue.trim() } : {}) }); setNotice(`Barcode ${r.value} assigned to ${assignVariant.sku}.`); setAssignValue(""); setAssignVariant(null); } catch (err) { setError(message(err, "Could not assign the barcode.")); } }}>
              <VariantPicker id="b-var" label="Product for barcode" required value={assignVariant} onChange={setAssignVariant} />
              <div><Label htmlFor="b-val">Existing EAN-13 (blank = make one)</Label><Input id="b-val" inputMode="numeric" value={assignValue} onChange={(e) => setAssignValue(e.target.value)} /></div>
              <Button type="submit" variant="outline">Assign barcode</Button>
            </form>
          </Card>
        </>
      )}
    </div>
  );
}
