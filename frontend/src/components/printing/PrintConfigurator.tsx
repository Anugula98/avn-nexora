"use client";

import React, { useEffect, useMemo, useState } from "react";
import Link from "next/link";
import dynamic from "next/dynamic";
import { AlertTriangle, CheckCircle2, Upload } from "lucide-react";
import { Button } from "@/components/ui/button";
import { ApiError } from "@/services/api";
import { submitQuoteRequest, type QuoteRequestDto } from "@/services/quotations";
import {
  checkFitsAnyPrinter,
  completeModelUpload,
  computeScaledDimensions,
  configureModelFile,
  estimateSavedPrint,
  getModelDownloadUrl,
  getModelFile,
  getPrintOptions,
  initModelUpload,
  type ModelConfigurationDto,
  type ModelFileDto,
  type PrintOptionsResponse,
  uploadFileToSignedUrl,
} from "@/services/printing";
const ModelViewer3D = dynamic(() => import("./ModelViewer3D").then((module) => module.ModelViewer3D), {
  ssr: false,
  loading: () => <p role="status" className="p-4 text-sm text-muted-foreground">Loading the model viewer…</p>,
});

export function PrintConfigurator() {
  const [options, setOptions] = useState<PrintOptionsResponse | null>(null);
  const [optionsError, setOptionsError] = useState<string>("");

  const [modelFile, setModelFile] = useState<ModelFileDto | null>(null);
  const [signedUrl, setSignedUrl] = useState<string | null>(null);
  const [uploading, setUploading] = useState(false);
  const [uploadError, setUploadError] = useState<string>("");

  const [scaleUnit, setScaleUnit] = useState<"percent" | "mm">("percent");
  const [scalePercent, setScalePercent] = useState<number>(100);
  const [printerId, setPrinterId] = useState<number>(0);

  const [materialId, setMaterialId] = useState<number>(0);
  const [colorId, setColorId] = useState<number>(0);
  const [layerHeightId, setLayerHeightId] = useState<number>(0);
  const [infillId, setInfillId] = useState<number>(0);
  const [finishId, setFinishId] = useState<number>(0);
  const [deliveryOptionId, setDeliveryOptionId] = useState<number>(0);
  const [supportsEnabled, setSupportsEnabled] = useState<boolean>(false);
  const [quantity, setQuantity] = useState<number>(1);
  const [notes, setNotes] = useState<string>("");

  const [submitting, setSubmitting] = useState(false);
  const [submitError, setSubmitError] = useState<string>("");
  const [savedConfig, setSavedConfig] = useState<ModelConfigurationDto | null>(null);
  const [quoteSubmitting, setQuoteSubmitting] = useState(false);
  const [createdQuote, setCreatedQuote] = useState<QuoteRequestDto | null>(null);
  const [estimate, setEstimate] = useState<{ id: string; total?: string }>();
  const [estimating, setEstimating] = useState(false);

  useEffect(() => {
    let active = true;
    getPrintOptions()
      .then((res) => {
        if (!active) return;
        setOptions(res);
        if (res.materials.length > 0) {
          setMaterialId(res.materials[0].id);
        }
        if (res.delivery_options.length > 0) {
          setDeliveryOptionId(res.delivery_options[0].id);
        }
      })
      .catch((err) => {
        if (!active) return;
        setOptionsError(
          err instanceof ApiError ? err.message : "Could not load printing options."
        );
      });
    return () => {
      active = false;
    };
  }, []);

  // Poll analysis while pending
  useEffect(() => {
    if (!modelFile || modelFile.manual_review_required) return;
    if (modelFile.analysis_status !== "pending") return;

    const timer = setInterval(() => {
      getModelFile(modelFile.id)
        .then((updated) => {
          setModelFile(updated);
        })
        .catch(() => undefined);
    }, 2000);
    return () => clearInterval(timer);
  }, [modelFile]);

  const selectedMaterial = useMemo(
    () => options?.materials.find((m) => m.id === materialId) ?? null,
    [options, materialId]
  );

  const compatibleColors = useMemo(
    () => (options?.colors ?? []).filter((c) => c.material_ids.includes(materialId)),
    [options, materialId]
  );
  const compatibleLayerHeights = useMemo(
    () => (options?.layer_heights ?? []).filter((l) => l.material_ids.includes(materialId)),
    [options, materialId]
  );
  const compatibleInfills = useMemo(
    () => (options?.infill_options ?? []).filter((i) => i.material_ids.includes(materialId)),
    [options, materialId]
  );
  const compatibleFinishes = useMemo(
    () => (options?.finish_options ?? []).filter((f) => f.material_ids.includes(materialId)),
    [options, materialId]
  );

  const effectiveColorId = compatibleColors.some((c) => c.id === colorId)
    ? colorId
    : (compatibleColors[0]?.id ?? 0);
  const effectiveLayerHeightId = compatibleLayerHeights.some((l) => l.id === layerHeightId)
    ? layerHeightId
    : (compatibleLayerHeights[0]?.id ?? 0);
  const effectiveInfillId = compatibleInfills.some((i) => i.id === infillId)
    ? infillId
    : (compatibleInfills[0]?.id ?? 0);
  const effectiveFinishId = compatibleFinishes.some((f) => f.id === finishId)
    ? finishId
    : (compatibleFinishes[0]?.id ?? 0);

  const selectedColor = compatibleColors.find((c) => c.id === effectiveColorId) ?? null;

  const baseDims = modelFile?.analysis_result?.bounding_box_mm;
  const scaledDims = useMemo(
    () => computeScaledDimensions(baseDims, scalePercent),
    [baseDims, scalePercent]
  );

  const fitsAnyPrinter = useMemo(() => {
    if (!options) return true;
    return checkFitsAnyPrinter(scaledDims, options.printers);
  }, [options, scaledDims]);

  const printers = options?.printers ?? [];
  const previewPrinter = printers.find((printer) => printer.id === printerId) ?? printers[0] ?? null;

  const plainWarnings = useMemo(() => {
    const list: string[] = [...(modelFile?.analysis_result?.warnings ?? [])];
    if (
      scaledDims &&
      !fitsAnyPrinter &&
      !list.some((w) => w.toLowerCase().includes("build volume"))
    ) {
      list.push("At this scale, the model exceeds the build volume of all registered printers.");
    }
    return list;
  }, [modelFile, scaledDims, fitsAnyPrinter]);

  async function handleFileChange(event: React.ChangeEvent<HTMLInputElement>) {
    const file = event.target.files?.[0];
    if (!file) return;

    setUploading(true);
    setUploadError("");
    setSavedConfig(null);
    setSignedUrl(null);
    setScalePercent(100);

    try {
      const init = await initModelUpload(file);
      await uploadFileToSignedUrl(init.upload_url, file);
      const completed = await completeModelUpload(init.file.id);
      setModelFile(completed);
      if (completed.format !== "step") {
        const url = await getModelDownloadUrl(completed.id);
        setSignedUrl(url);
      }
    } catch (err) {
      setUploadError(
        err instanceof ApiError || err instanceof Error
          ? err.message
          : "Could not upload model file."
      );
    } finally {
      setUploading(false);
    }
  }

  function handleTargetWidthMmChange(value: string) {
    if (!baseDims || baseDims.x <= 0) return;
    const targetX = Number(value);
    if (!Number.isFinite(targetX) || targetX <= 0) return;
    const pct = Math.max(5, Math.min(5000, Number(((targetX / baseDims.x) * 100).toFixed(2))));
    setScalePercent(pct);
  }

  async function handleSubmit(event: React.FormEvent) {
    event.preventDefault();
    if (!modelFile) return;

    setSubmitting(true);
    setSubmitError("");
    setSavedConfig(null);
    try {
      const cfg = await configureModelFile(modelFile.id, {
        material_id: materialId,
        color_id: effectiveColorId,
        layer_height_id: effectiveLayerHeightId,
        infill_id: effectiveInfillId,
        finish_id: effectiveFinishId,
        delivery_option_id: deliveryOptionId,
        supports_enabled: selectedMaterial?.supports_allowed ? supportsEnabled : false,
        quantity,
        scale_percent: scalePercent,
        notes,
      });
      setSavedConfig(cfg);
    } catch (err) {
      setSubmitError(
        err instanceof ApiError ? err.message : "Could not save model configuration."
      );
    } finally {
      setSubmitting(false);
    }
  }

  async function handleRequestQuote() {
    if (!savedConfig) return;
    setQuoteSubmitting(true);
    setSubmitError("");
    try {
      const q = await submitQuoteRequest(savedConfig.id, notes);
      setCreatedQuote(q);
    } catch (err) {
      setSubmitError(
        err instanceof ApiError ? err.message : "Sign in to submit a quote request."
      );
    } finally {
      setQuoteSubmitting(false);
    }
  }

  async function handleEstimate() {
    if (!savedConfig) return;
    const id = savedConfig.id;
    setEstimating(true);
    try {
      const response = await estimateSavedPrint(id);
      setEstimate({ id, total: response.breakdown.total_inr });
    } catch {
      setEstimate({ id });
    } finally {
      setEstimating(false);
    }
  }

  const currentStep = createdQuote ? 3 : savedConfig ? 2 : modelFile ? 1 : 0;

  return (
    <div className="space-y-6">
      <ol className="grid gap-2 text-sm sm:grid-cols-3" aria-label="Custom print progress">
        {["Upload model", "Set print options", "Review and request quote"].map((step, index) => (
          <li
            key={step} aria-current={index === currentStep ? "step" : undefined}
            className={`flex items-center gap-2 rounded-md border px-3 py-2 ${index === currentStep ? "border-primary bg-surface font-semibold" : "border-border text-muted-foreground"}`}
          >
            {index < currentStep ? <CheckCircle2 size={16} aria-label="Complete" /> : <span aria-hidden="true">{index + 1}.</span>}
            {step}
          </li>
        ))}
      </ol>
      <section className="rounded-xl border border-border bg-surface p-4 sm:p-6">
        <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
          <div>
            <h2 className="text-lg font-semibold text-foreground">1. Upload 3D Model</h2>
            <p className="text-sm text-muted-foreground">
              Supported formats: STL, 3MF, OBJ (3D preview) and STEP (manual engineering review).
            </p>
          </div>
          <label
            htmlFor="model-file-input"
            className="inline-flex cursor-pointer items-center justify-center gap-2 rounded-md bg-primary px-4 py-2 text-sm font-semibold text-primary-foreground hover:opacity-90 focus-within:ring-2 focus-within:ring-primary"
          >
            <Upload className="h-4 w-4" aria-hidden="true" />
            <span>{uploading ? "Uploading..." : "Choose 3D File"}</span>
            <input
              id="model-file-input"
              type="file"
              accept=".stl,.3mf,.obj,.step,.stp"
              onChange={handleFileChange}
              disabled={uploading}
              className="sr-only"
            />
          </label>
        </div>

        {uploadError && (
          <p role="alert" className="mt-3 text-sm font-medium text-red-700 dark:text-red-400">
            {uploadError}
          </p>
        )}

        {modelFile && (
          <div className="mt-4 flex flex-wrap items-center gap-3 text-xs text-muted-foreground">
            <span className="font-semibold text-foreground">{modelFile.original_name}</span>
            <span>Format: {modelFile.format.toUpperCase()}</span>
            <span>Analysis: {modelFile.analysis_status}</span>
            {modelFile.analysis_result?.triangle_count !== undefined && (
              <span>Triangles: {modelFile.analysis_result.triangle_count.toLocaleString()}</span>
            )}
          </div>
        )}
      </section>

      {plainWarnings.length > 0 && (
        <section
          role="status"
          aria-label="Model analysis warnings"
          className="rounded-xl border border-amber-500/40 bg-amber-500/10 p-4 text-sm text-foreground"
        >
          <div className="flex items-start gap-2">
            <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-amber-500" aria-hidden="true" />
            <ul className="list-disc space-y-1 pl-4">
              {plainWarnings.map((warning) => (
                <li key={warning}>{warning}</li>
              ))}
            </ul>
          </div>
        </section>
      )}

      {modelFile?.analysis_error && (
        <p role="alert" className="rounded-lg border border-red-500/40 bg-red-500/10 p-4 text-sm text-red-700 dark:text-red-400">
          {modelFile.analysis_error}
        </p>
      )}

      <div className="grid gap-6 lg:grid-cols-12">
        <div className="lg:col-span-7 space-y-4">
          <ModelViewer3D
            signedUrl={signedUrl}
            format={modelFile?.format ?? null}
            scalePercent={scalePercent}
            colorHex={selectedColor?.hex_code ?? "#06B6D4"}
            dimensionsMm={scaledDims}
            fitsAnyPrinter={fitsAnyPrinter}
            printer={previewPrinter}
          />

          {baseDims && (
            <div className="rounded-xl border border-border bg-surface p-4 space-y-3">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <h3 className="text-sm font-semibold text-foreground">Scale &amp; Dimensions</h3>
                <div className="inline-flex rounded-md border border-border p-0.5 text-xs">
                  <button
                    type="button"
                    onClick={() => setScaleUnit("percent")}
                    className={`rounded px-2.5 py-1 font-medium ${
                      scaleUnit === "percent"
                        ? "bg-primary text-primary-foreground"
                        : "text-muted-foreground"
                    }`}
                  >
                    Percent (%)
                  </button>
                  <button
                    type="button"
                    onClick={() => setScaleUnit("mm")}
                    className={`rounded px-2.5 py-1 font-medium ${
                      scaleUnit === "mm"
                        ? "bg-primary text-primary-foreground"
                        : "text-muted-foreground"
                    }`}
                  >
                    Width (mm)
                  </button>
                </div>
              </div>

              {printers.length > 0 && (
                <div>
                  <label htmlFor="preview-printer" className="block text-xs font-medium text-muted-foreground mb-1">
                    Show build volume of
                  </label>
                  <select
                    id="preview-printer"
                    value={previewPrinter?.id ?? 0}
                    onChange={(e) => setPrinterId(Number(e.target.value))}
                    className="w-full rounded-md border border-border bg-background px-3 py-2 text-sm text-foreground"
                  >
                    {printers.map((printer) => (
                      <option key={printer.id} value={printer.id}>
                        {printer.name} ({printer.build_volume_x_mm} × {printer.build_volume_y_mm} × {printer.build_volume_z_mm} mm)
                      </option>
                    ))}
                  </select>
                </div>
              )}

              <input
                type="range"
                aria-label="Scale slider (percent)"
                min={5}
                max={Math.max(300, Math.ceil(scalePercent))}
                value={scalePercent}
                onChange={(e) => setScalePercent(Number(e.target.value))}
                className="w-full accent-primary"
              />

              {scaleUnit === "percent" ? (
                <div>
                  <label htmlFor="scale-percent-input" className="block text-xs font-medium text-muted-foreground mb-1">
                    Scale (%)
                  </label>
                  <input
                    id="scale-percent-input"
                    type="number"
                    min={5}
                    max={5000}
                    step={1}
                    value={scalePercent}
                    onChange={(e) => setScalePercent(Math.max(5, Number(e.target.value) || 100))}
                    className="w-full rounded-md border border-border bg-background px-3 py-2 text-sm text-foreground"
                  />
                </div>
              ) : (
                <div>
                  <label htmlFor="scale-mm-input" className="block text-xs font-medium text-muted-foreground mb-1">
                    Target Width X (mm)
                  </label>
                  <input
                    id="scale-mm-input"
                    type="number"
                    min={1}
                    step={0.5}
                    value={scaledDims?.x ?? baseDims.x}
                    onChange={(e) => handleTargetWidthMmChange(e.target.value)}
                    className="w-full rounded-md border border-border bg-background px-3 py-2 text-sm text-foreground"
                  />
                </div>
              )}

              {scaledDims && (
                <p className="text-xs text-muted-foreground">
                  Current dimensions: <strong className="text-foreground">{scaledDims.x} × {scaledDims.y} × {scaledDims.z} mm</strong> ({scalePercent}%)
                </p>
              )}
            </div>
          )}
        </div>

        <form
          onSubmit={handleSubmit}
          onChange={() => { setSavedConfig(null); setCreatedQuote(null); }}
          aria-label="Print configuration"
          className="lg:col-span-5 rounded-xl border border-border bg-surface p-4 sm:p-6 space-y-4"
        >
          <h2 className="text-lg font-semibold text-foreground">2. Configure Print</h2>

          {optionsError && (
            <p role="alert" className="text-sm text-red-700 dark:text-red-400">
              {optionsError}
            </p>
          )}

          <div>
            <label htmlFor="print-material" className="block text-sm font-medium text-foreground mb-1">
              Material
            </label>
            <select
              id="print-material"
              value={materialId}
              onChange={(e) => setMaterialId(Number(e.target.value))}
              className="w-full rounded-md border border-border bg-background px-3 py-2 text-sm text-foreground"
              required
            >
              {(options?.materials ?? []).map((mat) => (
                <option key={mat.id} value={mat.id}>
                  {mat.name}
                </option>
              ))}
            </select>
          </div>

          <div>
            <span className="block text-sm font-medium text-foreground mb-1.5">Colour</span>
            <div className="flex flex-wrap gap-2" role="radiogroup" aria-label="Colour">
              {compatibleColors.map((col) => {
                const selected = col.id === effectiveColorId;
                return (
                  <button
                    key={col.id}
                    type="button"
                    role="radio"
                    aria-checked={selected}
                    onClick={() => setColorId(col.id)}
                    className={`inline-flex items-center gap-2 rounded-md border px-2.5 py-1.5 text-xs font-medium ${
                      selected
                        ? "border-primary bg-primary/10 text-foreground"
                        : "border-border bg-background text-muted-foreground"
                    }`}
                  >
                    <span
                      className="inline-block h-3.5 w-3.5 rounded-full border border-border"
                      style={{ backgroundColor: col.hex_code }}
                      aria-hidden="true"
                    />
                    <span>{col.name}</span>
                  </button>
                );
              })}
            </div>
          </div>

          <div className="grid gap-3 sm:grid-cols-2">
            <div>
              <label htmlFor="print-layer-height" className="block text-sm font-medium text-foreground mb-1">
                Layer Height
              </label>
              <select
                id="print-layer-height"
                value={effectiveLayerHeightId}
                onChange={(e) => setLayerHeightId(Number(e.target.value))}
                className="w-full rounded-md border border-border bg-background px-3 py-2 text-sm text-foreground"
                required
              >
                {compatibleLayerHeights.map((lh) => (
                  <option key={lh.id} value={lh.id}>
                    {lh.label}
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label htmlFor="print-infill" className="block text-sm font-medium text-foreground mb-1">
                Infill
              </label>
              <select
                id="print-infill"
                value={effectiveInfillId}
                onChange={(e) => setInfillId(Number(e.target.value))}
                className="w-full rounded-md border border-border bg-background px-3 py-2 text-sm text-foreground"
                required
              >
                {compatibleInfills.map((inf) => (
                  <option key={inf.id} value={inf.id}>
                    {inf.label}
                  </option>
                ))}
              </select>
            </div>
          </div>

          <div className="grid gap-3 sm:grid-cols-2">
            <div>
              <label htmlFor="print-finish" className="block text-sm font-medium text-foreground mb-1">
                Finishing
              </label>
              <select
                id="print-finish"
                value={effectiveFinishId}
                onChange={(e) => setFinishId(Number(e.target.value))}
                className="w-full rounded-md border border-border bg-background px-3 py-2 text-sm text-foreground"
                required
              >
                {compatibleFinishes.map((fin) => (
                  <option key={fin.id} value={fin.id}>
                    {fin.name}
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label htmlFor="print-delivery" className="block text-sm font-medium text-foreground mb-1">
                Delivery Preference
              </label>
              <select
                id="print-delivery"
                value={deliveryOptionId}
                onChange={(e) => setDeliveryOptionId(Number(e.target.value))}
                className="w-full rounded-md border border-border bg-background px-3 py-2 text-sm text-foreground"
                required
              >
                {(options?.delivery_options ?? []).map((del) => (
                  <option key={del.id} value={del.id}>
                    {del.name}
                    {del.estimated_days_label ? ` (${del.estimated_days_label})` : ""}
                  </option>
                ))}
              </select>
            </div>
          </div>

          <div className="grid gap-3 sm:grid-cols-2 items-end">
            <div>
              <label htmlFor="print-quantity" className="block text-sm font-medium text-foreground mb-1">
                Quantity
              </label>
              <input
                id="print-quantity"
                type="number"
                min={1}
                max={1000}
                value={quantity}
                onChange={(e) => setQuantity(Math.max(1, Number(e.target.value) || 1))}
                className="w-full rounded-md border border-border bg-background px-3 py-2 text-sm text-foreground"
              />
            </div>

            {selectedMaterial?.supports_allowed && (
              <label className="flex items-center gap-2 py-2 text-sm font-medium text-foreground">
                <input
                  id="print-supports"
                  type="checkbox"
                  checked={supportsEnabled}
                  onChange={(e) => setSupportsEnabled(e.target.checked)}
                  className="h-4 w-4 rounded border-border"
                />
                <span>Include Supports</span>
              </label>
            )}
          </div>

          <div>
            <label htmlFor="print-notes" className="block text-sm font-medium text-foreground mb-1">
              Notes (optional)
            </label>
            <textarea
              id="print-notes"
              rows={2}
              value={notes}
              onChange={(e) => setNotes(e.target.value)}
              placeholder="Orientation preferences or tolerances..."
              className="w-full rounded-md border border-border bg-background px-3 py-2 text-sm text-foreground"
            />
          </div>

          {submitError && (
            <p role="alert" className="text-sm font-medium text-red-700 dark:text-red-400">
              {submitError}
            </p>
          )}

          {savedConfig && (
            <div
              role="status"
              className="space-y-2 rounded-md border border-emerald-500/40 bg-emerald-500/10 p-3 text-sm text-foreground"
            >
              <div className="flex items-start gap-2">
                <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-emerald-500" aria-hidden="true" />
                <span>
                  Configuration saved for <strong>{savedConfig.material_name}</strong> ({savedConfig.color_name}, {savedConfig.layer_height_label}, qty {savedConfig.quantity}).
                </span>
              </div>
              {!createdQuote ? (
                <div className="flex flex-wrap gap-2">
                  {!modelFile?.manual_review_required && (
                    <Button type="button" variant="outline" onClick={() => void handleEstimate()} disabled={estimating}>
                      {estimating ? "Calculating estimate…" : "Estimate print cost"}
                    </Button>
                  )}
                  <Button
                  type="button"
                  onClick={handleRequestQuote}
                  disabled={quoteSubmitting}
                >
                  {quoteSubmitting ? "Submitting Quote Request..." : "Request Quote"}
                  </Button>
                </div>
              ) : (
                <p className="text-xs">
                  Quote <strong>{createdQuote.quote_number}</strong> submitted!{" "}
                  <Link href={`/quotes/${createdQuote.id}`} className="underline text-primary">
                    View quote status
                  </Link>
                </p>
              )}
              {estimate?.id === savedConfig.id && (
                <p>{estimate.total
                  ? `Estimated print cost ₹${estimate.total} including tax, before shipping. Request a quote for the final price.`
                  : "An automated estimate is unavailable. Request a manual quote for this configuration."}</p>
              )}
            </div>
          )}

          <Button
            type="submit"
            disabled={!modelFile || !options || submitting || uploading}
            className="w-full"
          >
            {submitting ? "Saving Configuration..." : "Save Configuration"}
          </Button>
        </form>
      </div>
    </div>
  );
}
