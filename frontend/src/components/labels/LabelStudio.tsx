"use client";

import React, { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { AccessDenied, accessDeniedStatus, type DeniedStatus } from "@/components/layout/AccessDenied";
import { ApiError } from "@/services/api";
import {
  getLabelTemplate,
  listLabelVariables,
  previewLabelTemplate,
  publishLabelTemplate,
  saveLabelDraft,
  type LabelTemplateDetail,
} from "@/services/labels";
import {
  type VariableMap,
  clampBox,
  commit,
  duplicateElement,
  fillSample,
  localProblems,
  newElement,
  redo,
  replace,
  round2,
  snap,
  startHistory,
  undo,
  variableMap,
  type ElementType,
  type History,
  type LabelElement,
  type Layout,
} from "@/lib/labelLayout";

const GRIDS = [0, 0.5, 1, 2];
const PT_TO_MM = 25.4 / 72;
const ADD: { type: ElementType; label: string }[] = [
  { type: "text", label: "Add text" },
  { type: "barcode", label: "Add barcode" },
  { type: "qr", label: "Add QR code" },
  { type: "line", label: "Add line" },
  { type: "rect", label: "Add box" },
];

type Drag = {
  id: string;
  mode: "move" | "resize";
  startX: number;
  startY: number;
  origin: LabelElement;
  moved: boolean;
};

function errorText(err: unknown, fallback: string): string {
  return err instanceof ApiError ? err.message : fallback;
}

function ElementView({ el, zoom, selected, variables }: { el: LabelElement; zoom: number; selected: boolean; variables: VariableMap }) {
  const box: React.CSSProperties = {
    position: "absolute",
    left: el.x * zoom,
    top: el.y * zoom,
    width: el.w * zoom,
    height: Math.max(el.h * zoom, 2),
    transform: el.rotation ? `rotate(${el.rotation}deg)` : undefined,
    outline: selected ? "2px solid var(--color-primary, #2563eb)" : "1px dashed rgba(100,116,139,.5)",
    cursor: el.locked ? "not-allowed" : "move",
    overflow: "hidden",
    boxSizing: "border-box",
    touchAction: "none",
  };
  if (el.type === "text") {
    return (
      <div style={{ ...box, fontSize: (el.font_size ?? 8) * PT_TO_MM * zoom, fontWeight: el.bold ? 700 : 400, textAlign: el.align ?? "left", lineHeight: 1.15, whiteSpace: el.wrap ? "normal" : "nowrap", color: "#000" }}>
        {fillSample(el.text ?? "", variables)}
      </div>
    );
  }
  if (el.type === "barcode") {
    return (
      <div style={{ ...box, background: "repeating-linear-gradient(90deg,#000 0 2px,#fff 2px 4px,#000 4px 5px,#fff 5px 8px)" }}>
        <span className="absolute bottom-0 left-0 bg-white px-1 text-[9px] text-black">{fillSample(el.data ?? "", variables)}</span>
      </div>
    );
  }
  if (el.type === "qr") {
    return (
      <div style={{ ...box, background: "repeating-conic-gradient(#000 0 25%,#fff 0 50%) 0 0/8px 8px" }} />
    );
  }
  if (el.type === "line") {
    return <div style={{ ...box, outline: "none", borderTop: el.h <= el.w ? "2px solid #000" : undefined, borderLeft: el.h > el.w ? "2px solid #000" : undefined, background: selected ? "rgba(37,99,235,.15)" : undefined }} />;
  }
  return <div style={{ ...box, border: "2px solid #000", background: "transparent" }} />;
}

export default function LabelStudio({ templateId }: { templateId: number }) {
  const [template, setTemplate] = useState<LabelTemplateDetail | null>(null);
  const [variables, setVariables] = useState<VariableMap>({});
  const [hist, setHist] = useState<History | null>(null);
  const [width, setWidth] = useState(50);
  const [height, setHeight] = useState(30);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [zoom, setZoom] = useState(8);
  const [grid, setGrid] = useState(1);
  const [dirty, setDirty] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [denied, setDenied] = useState<DeniedStatus | null>(null);
  const [busy, setBusy] = useState(false);
  const [previewUrl, setPreviewUrl] = useState<string | null>(null);
  const drag = useRef<Drag | null>(null);
  const lastEdit = useRef<{ key: string; at: number }>({ key: "", at: 0 });

  const layout = hist?.present ?? null;
  const selected = layout?.elements.find((e) => e.id === selectedId) ?? null;
  const problems = useMemo(() => (layout ? localProblems(layout, width, height, variables) : []), [layout, width, height, variables]);

  useEffect(() => {
    Promise.all([getLabelTemplate(templateId), listLabelVariables()])
      .then(([t, vars]) => {
        setVariables(variableMap(vars));
        setTemplate(t);
        // Open the draft if there is one, else the live version.
        const version = t.versions.find((v) => v.status === "draft") ?? t.versions.find((v) => v.status === "published") ?? t.versions[0];
        setHist(startHistory(version?.schema_json ?? { schema_version: 1, elements: [] }));
        setWidth(Number(version?.width_mm ?? t.width_mm));
        setHeight(Number(version?.height_mm ?? t.height_mm));
      })
      .catch((err) => {
        const status = accessDeniedStatus(err);
        if (status) setDenied(status);
        else setError(err instanceof ApiError && err.status === 404 ? "Label management is switched off, or this template does not exist." : errorText(err, "Could not load the template."));
      });
  }, [templateId]);

  useEffect(() => () => { if (previewUrl) URL.revokeObjectURL(previewUrl); }, [previewUrl]);

  const change = useCallback((next: Layout, key?: string) => {
    setDirty(true);
    setNotice(null);
    setHist((h) => {
      if (!h) return h;
      const now = Date.now();
      // Typing in one field is one undo step, not one per key.
      if (key && lastEdit.current.key === key && now - lastEdit.current.at < 800) {
        lastEdit.current.at = now;
        return replace(h, next);
      }
      lastEdit.current = { key: key ?? "", at: now };
      return commit(h, next);
    });
  }, []);

  const patch = (id: string, fields: Partial<LabelElement>, key?: string) => {
    if (!layout) return;
    change({ ...layout, elements: layout.elements.map((e) => (e.id === id ? clampBox({ ...e, ...fields }, width, height) : e)) }, key ? `${id}:${key}` : undefined);
  };

  const add = (type: ElementType) => {
    if (!layout) return;
    const el = newElement(type, layout.elements, width, height);
    change({ ...layout, elements: [...layout.elements, el] });
    setSelectedId(el.id);
  };

  const remove = () => {
    if (!layout || !selected) return;
    change({ ...layout, elements: layout.elements.filter((e) => e.id !== selected.id) });
    setSelectedId(null);
  };

  const duplicate = () => {
    if (!layout || !selected) return;
    const copy = duplicateElement(selected, layout.elements, width, height);
    change({ ...layout, elements: [...layout.elements, copy] });
    setSelectedId(copy.id);
  };

  const doUndo = () => { setHist((h) => (h ? undo(h) : h)); setDirty(true); };
  const doRedo = () => { setHist((h) => (h ? redo(h) : h)); setDirty(true); };

  // ---- pointer drag / resize ----
  function startDrag(e: React.PointerEvent, el: LabelElement, mode: "move" | "resize") {
    e.stopPropagation();
    setSelectedId(el.id);
    if (el.locked) return;
    (e.currentTarget as HTMLElement).setPointerCapture?.(e.pointerId);
    drag.current = { id: el.id, mode, startX: e.clientX, startY: e.clientY, origin: el, moved: false };
  }

  function onPointerMove(e: React.PointerEvent) {
    const d = drag.current;
    if (!d || !hist) return;
    const dx = (e.clientX - d.startX) / zoom;
    const dy = (e.clientY - d.startY) / zoom;
    const next = d.mode === "move"
      ? { ...d.origin, x: snap(d.origin.x + dx, grid), y: snap(d.origin.y + dy, grid) }
      : { ...d.origin, w: snap(d.origin.w + dx, grid), h: d.origin.type === "line" && d.origin.h === 0 ? 0 : snap(d.origin.h + dy, grid) };
    const elements = hist.present.elements.map((x) => (x.id === d.id ? clampBox(next, width, height) : x));
    setHist((h) => {
      if (!h) return h;
      const updated = { ...h.present, elements };
      if (!d.moved) { d.moved = true; return commit(h, updated); } // first movement opens one undo step
      return replace(h, updated);
    });
    setDirty(true);
  }

  const endDrag = () => { drag.current = null; };

  function onKeyDown(e: React.KeyboardEvent) {
    const mod = e.ctrlKey || e.metaKey;
    if (mod && e.key.toLowerCase() === "z") { e.preventDefault(); if (e.shiftKey) doRedo(); else doUndo(); return; }
    if (mod && e.key.toLowerCase() === "y") { e.preventDefault(); doRedo(); return; }
    if (!selected) return;
    if (e.key === "Delete" || e.key === "Backspace") { e.preventDefault(); remove(); return; }
    const step = (grid || 0.5) * (e.shiftKey ? 5 : 1);
    const move: Record<string, [number, number]> = { ArrowLeft: [-step, 0], ArrowRight: [step, 0], ArrowUp: [0, -step], ArrowDown: [0, step] };
    if (move[e.key] && !selected.locked) {
      e.preventDefault();
      patch(selected.id, { x: round2(selected.x + move[e.key][0]), y: round2(selected.y + move[e.key][1]) });
    }
  }

  // ---- server actions ----
  async function save(): Promise<boolean> {
    if (!layout) return false;
    setError(null);
    try {
      await saveLabelDraft(templateId, { layout, width_mm: String(width), height_mm: String(height) });
      setDirty(false);
      setNotice("Draft saved.");
      return true;
    } catch (err) {
      setError(errorText(err, "Could not save the draft."));
      return false;
    }
  }

  async function run(action: () => Promise<void>) {
    setBusy(true);
    try { await action(); } finally { setBusy(false); }
  }

  const onPreview = () => run(async () => {
    if (!layout) return;
    setError(null);
    try {
      const blob = await previewLabelTemplate(templateId, layout);
      setPreviewUrl(URL.createObjectURL(blob));
    } catch (err) {
      setError(errorText(err, "Could not make the preview."));
    }
  });

  const onPublish = () => run(async () => {
    if (!(await save())) return;
    try {
      const v = await publishLabelTemplate(templateId);
      setNotice(`Version ${v.version} is now live. Existing print jobs keep the version they used.`);
      setTemplate(await getLabelTemplate(templateId));
    } catch (err) {
      setError(errorText(err, "Could not publish."));
    }
  });

  if (denied) return <AccessDenied title="Label Studio" status={denied} />;
  if (!template || !layout || !hist) {
    return (
      <div className="space-y-4 py-4">
        <h1 className="text-3xl font-bold">Label Studio</h1>
        {error ? <div role="alert" className="rounded-md border border-red-500/40 bg-red-500/10 p-3 text-sm text-red-700 dark:text-red-300">{error}</div> : <p>Loading…</p>}
      </div>
    );
  }

  const live = template.versions.find((v) => v.status === "published");
  const canvasW = width * zoom;
  const canvasH = height * zoom;
  const gridPx = (grid || 1) * zoom;

  return (
    <div className="space-y-4 py-4" onKeyDown={onKeyDown}>
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-3xl font-bold">Label Studio: {template.name}</h1>
          <p className="text-sm text-muted-foreground">
            {width} × {height} mm · {live ? `live version ${live.version}` : "not published yet"} · {dirty ? "unsaved changes" : "saved"}
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <Button variant="outline" onClick={doUndo} disabled={hist.past.length === 0}>Undo</Button>
          <Button variant="outline" onClick={doRedo} disabled={hist.future.length === 0}>Redo</Button>
          <Button variant="outline" onClick={() => run(async () => { await save(); })} disabled={busy}>Save draft</Button>
          <Button variant="outline" onClick={onPreview} disabled={busy}>Preview PDF</Button>
          <Button onClick={onPublish} disabled={busy || layout.elements.length === 0}>Publish</Button>
        </div>
      </div>

      {error && <div role="alert" className="rounded-md border border-red-500/40 bg-red-500/10 p-3 text-sm text-red-700 dark:text-red-300">{error}</div>}
      {notice && <div role="status" className="rounded-md border border-green-600/40 bg-green-600/10 p-3 text-sm">{notice}</div>}
      {problems.length > 0 && (
        <ul className="rounded-md border border-amber-500/40 bg-amber-500/10 p-3 text-sm" aria-label="Layout problems">
          {problems.map((p) => <li key={p}>{p}</li>)}
        </ul>
      )}

      <div className="flex flex-wrap gap-2">
        {ADD.map((a) => <Button key={a.type} size="sm" variant="outline" onClick={() => add(a.type)}>{a.label}</Button>)}
        <Button size="sm" variant="outline" onClick={duplicate} disabled={!selected}>Duplicate</Button>
        <Button size="sm" variant="destructive" onClick={remove} disabled={!selected}>Delete</Button>
        <div className="ml-auto flex items-center gap-2 text-sm">
          <Label htmlFor="zoom">Zoom</Label>
          <input id="zoom" type="range" min={3} max={16} value={zoom} onChange={(e) => setZoom(Number(e.target.value))} />
          <Label htmlFor="grid">Snap</Label>
          <select id="grid" className="min-h-11 rounded-md border border-input bg-surface px-2" value={grid} onChange={(e) => setGrid(Number(e.target.value))}>
            {GRIDS.map((g) => <option key={g} value={g}>{g === 0 ? "Off" : `${g} mm`}</option>)}
          </select>
        </div>
      </div>

      <div className="grid gap-4 lg:grid-cols-[1fr_20rem]">
        <Card className="overflow-auto p-4">
          <div
            role="application"
            aria-label={`Label canvas, ${width} by ${height} millimetres. Arrow keys move the selected element.`}
            tabIndex={0}
            onPointerMove={onPointerMove}
            onPointerUp={endDrag}
            onPointerCancel={endDrag}
            onPointerDown={() => setSelectedId(null)}
            style={{ position: "relative", width: canvasW, height: canvasH, background: `#fff linear-gradient(rgba(0,0,0,.08) 1px,transparent 1px) 0 0/${gridPx}px ${gridPx}px, linear-gradient(90deg,rgba(0,0,0,.08) 1px,transparent 1px) 0 0/${gridPx}px ${gridPx}px`, boxShadow: "0 0 0 1px rgba(0,0,0,.4)" }}
          >
            {layout.elements.map((el) => (
              <div
                key={el.id}
                role="button"
                tabIndex={0}
                aria-label={`${el.type} ${el.id}${el.locked ? " (locked)" : ""}`}
                aria-pressed={el.id === selectedId}
                onPointerDown={(e) => startDrag(e, el, "move")}
                onKeyDown={(e) => {
                  if (e.key === "Enter" || e.key === " ") {
                    e.preventDefault();
                    setSelectedId(el.id);
                  }
                }}
              >
                <ElementView el={el} zoom={zoom} selected={el.id === selectedId} variables={variables} />
                {el.id === selectedId && !el.locked && (
                  <span
                    aria-hidden
                    onPointerDown={(e) => startDrag(e, el, "resize")}
                    style={{ position: "absolute", left: (el.x + el.w) * zoom - 6, top: (el.y + el.h) * zoom - 6, width: 12, height: 12, background: "#2563eb", cursor: "nwse-resize", touchAction: "none" }}
                  />
                )}
              </div>
            ))}
          </div>
          <p className="mt-2 text-xs text-muted-foreground">Sample data is shown. Barcodes are drawn as a pattern here; the preview PDF shows the real symbol.</p>
        </Card>

        <Card className="space-y-3 p-4">
          {selected ? (
            <>
              <h2 className="font-semibold">{selected.type} · {selected.id}</h2>
              <div className="grid grid-cols-2 gap-2">
                {(["x", "y", "w", "h"] as const).map((k) => (
                  <div key={k}>
                    <Label htmlFor={`p-${k}`}>{k.toUpperCase()} (mm)</Label>
                    <Input id={`p-${k}`} type="number" step="0.5" value={selected[k]} disabled={selected.locked} onChange={(e) => patch(selected.id, { [k]: Number(e.target.value) }, k)} />
                  </div>
                ))}
              </div>
              {(selected.type === "text" || selected.type === "barcode" || selected.type === "qr") && (
                <div>
                  <Label htmlFor="p-content">{selected.type === "text" ? "Text" : "Value"}</Label>
                  <Input id="p-content" value={(selected.type === "text" ? selected.text : selected.data) ?? ""} onChange={(e) => patch(selected.id, selected.type === "text" ? { text: e.target.value } : { data: e.target.value }, "content")} />
                  <Label htmlFor="p-var">Insert field</Label>
                  <select id="p-var" className="min-h-11 w-full rounded-md border border-input bg-surface px-2" value="" onChange={(e) => {
                    if (!e.target.value) return;
                    const token = `{{${e.target.value}}}`;
                    patch(selected.id, selected.type === "text" ? { text: `${selected.text ?? ""}${token}` } : { data: `${selected.data ?? ""}${token}` });
                  }}>
                    <option value="">Choose…</option>
                    {Object.values(variables).map((v) => <option key={v.name} value={v.name}>{v.label}</option>)}
                  </select>
                </div>
              )}
              {selected.type === "text" && (
                <div className="grid grid-cols-2 gap-2">
                  <div>
                    <Label htmlFor="p-size">Size (pt)</Label>
                    <Input id="p-size" type="number" min={3} max={72} step="0.5" value={selected.font_size ?? 8} onChange={(e) => patch(selected.id, { font_size: Number(e.target.value) }, "size")} />
                  </div>
                  <div>
                    <Label htmlFor="p-align">Align</Label>
                    <select id="p-align" className="min-h-11 w-full rounded-md border border-input bg-surface px-2" value={selected.align ?? "left"} onChange={(e) => patch(selected.id, { align: e.target.value as LabelElement["align"] })}>
                      <option value="left">Left</option><option value="center">Centre</option><option value="right">Right</option>
                    </select>
                  </div>
                  <label className="flex items-center gap-2 text-sm"><input type="checkbox" checked={!!selected.bold} onChange={(e) => patch(selected.id, { bold: e.target.checked })} />Bold</label>
                  <label className="flex items-center gap-2 text-sm"><input type="checkbox" checked={!!selected.wrap} onChange={(e) => patch(selected.id, { wrap: e.target.checked })} />Wrap lines</label>
                </div>
              )}
              {selected.type === "barcode" && (
                <div>
                  <Label htmlFor="p-sym">Symbology</Label>
                  <select id="p-sym" className="min-h-11 w-full rounded-md border border-input bg-surface px-2" value={selected.symbology ?? "code128"} onChange={(e) => patch(selected.id, { symbology: e.target.value as "ean13" | "code128" })}>
                    <option value="ean13">EAN-13</option><option value="code128">Code 128</option>
                  </select>
                </div>
              )}
              <div className="grid grid-cols-2 items-end gap-2">
                <div>
                  <Label htmlFor="p-rot">Rotation</Label>
                  <select id="p-rot" className="min-h-11 w-full rounded-md border border-input bg-surface px-2" value={selected.rotation ?? 0} onChange={(e) => patch(selected.id, { rotation: Number(e.target.value) as LabelElement["rotation"] })}>
                    {[0, 90, 180, 270].map((r) => <option key={r} value={r}>{r}°</option>)}
                  </select>
                </div>
                <label className="flex items-center gap-2 text-sm"><input type="checkbox" checked={!!selected.locked} onChange={(e) => patch(selected.id, { locked: e.target.checked })} />Locked</label>
              </div>
            </>
          ) : (
            <>
              <h2 className="font-semibold">Label size</h2>
              <p className="text-xs text-muted-foreground">Select an element to edit it. Changing the size applies to the next version you publish.</p>
              <div className="grid grid-cols-2 gap-2">
                <div>
                  <Label htmlFor="size-w">Width (mm)</Label>
                  <Input id="size-w" type="number" min={10} max={400} value={width} onChange={(e) => { setWidth(Number(e.target.value)); setDirty(true); }} />
                </div>
                <div>
                  <Label htmlFor="size-h">Height (mm)</Label>
                  <Input id="size-h" type="number" min={10} max={600} value={height} onChange={(e) => { setHeight(Number(e.target.value)); setDirty(true); }} />
                </div>
              </div>
              <h2 className="pt-2 font-semibold">Versions</h2>
              <ul className="text-sm">
                {template.versions.map((v) => <li key={v.id}>v{v.version}: {v.status}</li>)}
              </ul>
            </>
          )}
        </Card>
      </div>

      {previewUrl && (
        <Card className="space-y-2 p-4">
          <div className="flex items-center justify-between">
            <h2 className="font-semibold">Preview (sample data)</h2>
            <Button size="sm" variant="outline" onClick={() => setPreviewUrl(null)}>Close preview</Button>
          </div>
          <iframe title="Label preview" src={previewUrl} className="h-96 w-full rounded-md border border-input bg-white" />
        </Card>
      )}
    </div>
  );
}
