"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { AccessDenied, accessDeniedStatus, type DeniedStatus } from "@/components/layout/AccessDenied";
import { ApiError } from "@/services/api";
import { createLabelTemplate, listLabelTemplates, type LabelCategory, type LabelTemplate } from "@/services/labels";
import { SIZE_PRESETS } from "@/lib/labelLayout";

const CATEGORIES: LabelCategory[] = ["mrp", "barcode", "product", "shipping", "a4", "warranty", "batch"];

export default function LabelTemplates() {
  const router = useRouter();
  const [templates, setTemplates] = useState<LabelTemplate[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [denied, setDenied] = useState<DeniedStatus | null>(null);
  const [code, setCode] = useState("");
  const [name, setName] = useState("");
  const [category, setCategory] = useState<LabelCategory>("mrp");
  const [width, setWidth] = useState("50");
  const [height, setHeight] = useState("30");

  useEffect(() => {
    listLabelTemplates()
      .then(setTemplates)
      .catch((err) => {
        const status = accessDeniedStatus(err);
        if (status) setDenied(status);
        else setError(err instanceof ApiError && err.status === 404 ? "Label management is switched off. Turn on the label_management flag to use it." : err instanceof ApiError ? err.message : "Could not load templates.");
      });
  }, []);

  async function create(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    try {
      const made = await createLabelTemplate({ code, name, category, width_mm: width, height_mm: height });
      router.push(`/admin/labels/templates/${made.id}`);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not create the template.");
    }
  }

  if (denied) return <AccessDenied title="Label templates" status={denied} />;

  return (
    <div className="space-y-6 py-4">
      <h1 className="text-3xl font-bold">Label templates</h1>
      {error && <div role="alert" className="rounded-md border border-red-500/40 bg-red-500/10 p-3 text-sm text-red-700 dark:text-red-300">{error}</div>}
      {templates && (
        <>
          <Card className="p-4">
            <form onSubmit={create} className="grid items-end gap-3 md:grid-cols-6">
              <div><Label htmlFor="t-code">Code</Label><Input id="t-code" required pattern="[a-z0-9-]+" title="Lower-case letters, digits and -" value={code} onChange={(e) => setCode(e.target.value)} /></div>
              <div><Label htmlFor="t-name">Name</Label><Input id="t-name" required value={name} onChange={(e) => setName(e.target.value)} /></div>
              <div>
                <Label htmlFor="t-cat">Category</Label>
                <select id="t-cat" className="min-h-11 w-full rounded-md border border-input bg-surface px-2" value={category} onChange={(e) => setCategory(e.target.value as LabelCategory)}>
                  {CATEGORIES.map((c) => <option key={c} value={c}>{c}</option>)}
                </select>
              </div>
              <div>
                <Label htmlFor="t-preset">Size preset</Label>
                <select id="t-preset" className="min-h-11 w-full rounded-md border border-input bg-surface px-2" defaultValue="" onChange={(e) => {
                  const p = SIZE_PRESETS[Number(e.target.value)];
                  if (p) { setWidth(String(p.w)); setHeight(String(p.h)); }
                }}>
                  <option value="">Custom</option>
                  {SIZE_PRESETS.map((p, i) => <option key={p.name} value={i}>{p.name}</option>)}
                </select>
              </div>
              <div className="grid grid-cols-2 gap-2">
                <div><Label htmlFor="t-w">W mm</Label><Input id="t-w" type="number" min={10} max={400} required value={width} onChange={(e) => setWidth(e.target.value)} /></div>
                <div><Label htmlFor="t-h">H mm</Label><Input id="t-h" type="number" min={10} max={600} required value={height} onChange={(e) => setHeight(e.target.value)} /></div>
              </div>
              <Button type="submit">Create and design</Button>
            </form>
          </Card>
          <Card className="overflow-x-auto p-4">
            <table className="w-full text-left text-sm">
              <caption className="sr-only">Label templates</caption>
              <thead><tr><th scope="col" className="p-2">Name</th><th scope="col" className="p-2">Code</th><th scope="col" className="p-2">Category</th><th scope="col" className="p-2">Size</th><th scope="col" className="p-2">Live</th><th scope="col" className="p-2"><span className="sr-only">Open</span></th></tr></thead>
              <tbody>
                {templates.map((t) => (
                  <tr key={t.id} className="border-t">
                    <td className="p-2">{t.name}</td><td className="p-2">{t.code}</td><td className="p-2">{t.category}</td>
                    <td className="p-2">{Number(t.width_mm)} × {Number(t.height_mm)} mm</td>
                    <td className="p-2">{t.is_published ? "Yes" : "Not yet"}</td>
                    <td className="p-2"><Link className="font-semibold text-primary underline" href={`/admin/labels/templates/${t.id}`}>Design {t.name}</Link></td>
                  </tr>
                ))}
                {templates.length === 0 && <tr><td colSpan={6} className="p-2 text-muted-foreground">No templates yet.</td></tr>}
              </tbody>
            </table>
          </Card>
        </>
      )}
    </div>
  );
}
