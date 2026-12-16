"use client";

import React, { useEffect, useMemo, useState } from "react";
import Link from "next/link";
import dynamic from "next/dynamic";
import { icons } from "@/components/ui/icons";
import { Alert } from "@/components/ui/alert";
import { statusLabel } from "@/components/ui/badge";
import { Button, buttonVariants } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Checkbox } from "@/components/ui/checkbox";
import { Field } from "@/components/ui/field";
import { Input } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
import { Textarea } from "@/components/ui/textarea";
import { segment, segments } from "@/components/three/segments";
import { formatPrice } from "@/lib/price";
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
            className={`flex min-h-11 items-center gap-3 rounded-md border px-3 ${index === currentStep ? "border-primary bg-surface font-semibold" : "border-border text-muted-foreground"}`}
          >
            {index < currentStep
              ? <icons.done size={20} className="text-success" aria-label="Complete" />
              : <span aria-hidden="true" className="font-display font-bold">{index + 1}</span>}
            {step}
          </li>
        ))}
      </ol>

      <Card className="space-y-4">
        <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
          <div>
            <h2 className="text-xl font-bold">1. Upload your 3D model</h2>
            <p className="mt-1 text-muted-foreground">
              STL, 3MF and OBJ files show a 3D preview. Our engineers check STEP files by hand.
            </p>
          </div>
          <label
            htmlFor="model-file-input"
            className={buttonVariants({ size: "lg", className: `shrink-0 cursor-pointer has-[:focus-visible]:outline has-[:focus-visible]:outline-2 has-[:focus-visible]:outline-offset-2 has-[:focus-visible]:outline-primary ${uploading ? "opacity-60" : ""}` })}
          >
            {uploading
              ? <icons.loading size={20} className="animate-spin" aria-hidden="true" />
              : <icons.customPrint size={20} aria-hidden="true" />}
            <span>{uploading ? "Uploading…" : "Choose 3D File"}</span>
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

        {uploadError && <Alert>{uploadError}</Alert>}

        {modelFile && (
          <div className="flex flex-wrap items-center gap-x-4 gap-y-1 border-t border-border pt-4 text-sm text-muted-foreground">
            <span className="break-all font-semibold text-foreground">{modelFile.original_name}</span>
            <span>Format: {modelFile.format.toUpperCase()}</span>
            <span>Analysis: {statusLabel(modelFile.analysis_status)}</span>
            {modelFile.analysis_result?.triangle_count !== undefined && (
              <span>Triangles: {modelFile.analysis_result.triangle_count.toLocaleString("en-IN")}</span>
            )}
          </div>
        )}
      </Card>

      {plainWarnings.length > 0 && (
        <Alert tone="warning">
          <ul aria-label="Model analysis warnings" className="space-y-1">
            {plainWarnings.map((warning) => <li key={warning}>{warning}</li>)}
          </ul>
        </Alert>
      )}

      {modelFile?.analysis_error && <Alert>{modelFile.analysis_error}</Alert>}

      <div className="grid items-start gap-6 lg:grid-cols-12">
        <div className="min-w-0 space-y-4 lg:col-span-7">
          <ModelViewer3D
            signedUrl={signedUrl}
            format={modelFile?.format ?? null}
            scalePercent={scalePercent}
            colorHex={selectedColor?.hex_code ?? ""}
            dimensionsMm={scaledDims}
            fitsAnyPrinter={fitsAnyPrinter}
            printer={previewPrinter}
          />

          {baseDims && (
            <Card className="space-y-4">
              <div className="flex flex-wrap items-center justify-between gap-3">
                <h3 className="text-lg font-bold">Scale and size</h3>
                <div role="group" aria-label="Set the size by" className={segments}>
                  <button type="button" aria-pressed={scaleUnit === "percent"} onClick={() => setScaleUnit("percent")} className={segment(scaleUnit === "percent")}>
                    Percent (%)
                  </button>
                  <button type="button" aria-pressed={scaleUnit === "mm"} onClick={() => setScaleUnit("mm")} className={segment(scaleUnit === "mm")}>
                    Width (mm)
                  </button>
                </div>
              </div>

              {printers.length > 0 && (
                <Field label="Show build volume of">
                  <Select id="preview-printer" value={previewPrinter?.id ?? 0} onChange={(e) => setPrinterId(Number(e.target.value))}>
                    {printers.map((printer) => (
                      <option key={printer.id} value={printer.id}>
                        {printer.name} ({printer.build_volume_x_mm} × {printer.build_volume_y_mm} × {printer.build_volume_z_mm} mm)
                      </option>
                    ))}
                  </Select>
                </Field>
              )}

              <input
                type="range"
                aria-label="Scale slider (percent)"
                min={5}
                max={Math.max(300, Math.ceil(scalePercent))}
                value={scalePercent}
                onChange={(e) => setScalePercent(Number(e.target.value))}
                className="h-11 w-full cursor-pointer accent-primary"
              />

              {scaleUnit === "percent" ? (
                <Field label="Scale (%)">
                  <Input
                    id="scale-percent-input" type="number" inputMode="numeric" min={5} max={5000} step={1} value={scalePercent}
                    onChange={(e) => setScalePercent(Math.max(5, Number(e.target.value) || 100))}
                  />
                </Field>
              ) : (
                <Field label="Target width X (mm)">
                  <Input
                    id="scale-mm-input" type="number" inputMode="decimal" min={1} step={0.5} value={scaledDims?.x ?? baseDims.x}
                    onChange={(e) => handleTargetWidthMmChange(e.target.value)}
                  />
                </Field>
              )}

              {scaledDims && (
                <p className="text-sm text-muted-foreground">
                  Size now: <strong className="text-foreground">{scaledDims.x} × {scaledDims.y} × {scaledDims.z} mm</strong> ({scalePercent}%)
                </p>
              )}
            </Card>
          )}
        </div>

        <form
          onSubmit={handleSubmit}
          onChange={() => { setSavedConfig(null); setCreatedQuote(null); }}
          aria-label="Print configuration"
          className="min-w-0 lg:col-span-5"
        >
          <Card className="space-y-4">
            <h2 className="text-xl font-bold">2. Choose the print options</h2>

            {optionsError && <Alert>{optionsError}</Alert>}

            <Field label="Material">
              <Select id="print-material" value={materialId} onChange={(e) => setMaterialId(Number(e.target.value))} required>
                {(options?.materials ?? []).map((mat) => <option key={mat.id} value={mat.id}>{mat.name}</option>)}
              </Select>
            </Field>

            {compatibleColors.length > 0 && (
              <div>
                <span className="mb-1.5 block text-sm font-medium">Colour</span>
                <div className="flex flex-wrap gap-2" role="group" aria-label="Colour">
                  {compatibleColors.map((col) => {
                    const selected = col.id === effectiveColorId;
                    return (
                      <button
                        key={col.id}
                        type="button"
                        aria-pressed={selected}
                        onClick={() => setColorId(col.id)}
                        className={`inline-flex min-h-11 items-center gap-2 rounded-md border px-3 text-sm font-medium ${
                          selected ? "border-primary bg-primary/10 text-foreground" : "border-input text-muted-foreground hover:text-foreground"
                        }`}
                      >
                        <span className="size-4 rounded-full border border-input" style={{ backgroundColor: col.hex_code }} aria-hidden="true" />
                        <span>{col.name}</span>
                      </button>
                    );
                  })}
                </div>
              </div>
            )}

            <div className="grid gap-4 sm:grid-cols-2">
              <Field label="Layer height">
                <Select id="print-layer-height" value={effectiveLayerHeightId} onChange={(e) => setLayerHeightId(Number(e.target.value))} required>
                  {compatibleLayerHeights.map((lh) => <option key={lh.id} value={lh.id}>{lh.label}</option>)}
                </Select>
              </Field>
              <Field label="Infill">
                <Select id="print-infill" value={effectiveInfillId} onChange={(e) => setInfillId(Number(e.target.value))} required>
                  {compatibleInfills.map((inf) => <option key={inf.id} value={inf.id}>{inf.label}</option>)}
                </Select>
              </Field>
              <Field label="Finishing">
                <Select id="print-finish" value={effectiveFinishId} onChange={(e) => setFinishId(Number(e.target.value))} required>
                  {compatibleFinishes.map((fin) => <option key={fin.id} value={fin.id}>{fin.name}</option>)}
                </Select>
              </Field>
              <Field label="Delivery">
                <Select id="print-delivery" value={deliveryOptionId} onChange={(e) => setDeliveryOptionId(Number(e.target.value))} required>
                  {(options?.delivery_options ?? []).map((del) => (
                    <option key={del.id} value={del.id}>
                      {del.name}{del.estimated_days_label ? ` (${del.estimated_days_label})` : ""}
                    </option>
                  ))}
                </Select>
              </Field>
              <Field label="Quantity">
                <Input
                  id="print-quantity" type="number" inputMode="numeric" min={1} max={1000} value={quantity}
                  onChange={(e) => setQuantity(Math.max(1, Number(e.target.value) || 1))}
                />
              </Field>
              {selectedMaterial?.supports_allowed && (
                <Checkbox id="print-supports" className="self-end" checked={supportsEnabled} onChange={(e) => setSupportsEnabled(e.target.checked)}>
                  Include supports
                </Checkbox>
              )}
            </div>

            <Field label="Notes (optional)">
              <Textarea
                id="print-notes" rows={2} value={notes} onChange={(e) => setNotes(e.target.value)}
                placeholder="Which side faces up, or how exact it must be"
              />
            </Field>

            {submitError && <Alert>{submitError}</Alert>}

            {savedConfig && (
              <Alert tone="success">
                <div className="space-y-3">
                  <p>
                    Configuration saved for <strong>{savedConfig.material_name}</strong> ({savedConfig.color_name}, {savedConfig.layer_height_label}, qty {savedConfig.quantity}).
                  </p>
                  {!createdQuote ? (
                    <div className="flex flex-wrap gap-2">
                      <Button type="button" onClick={handleRequestQuote} loading={quoteSubmitting}>
                        {quoteSubmitting ? "Sending the request…" : "Request Quote"}
                      </Button>
                      {!modelFile?.manual_review_required && (
                        <Button type="button" variant="outline" onClick={() => void handleEstimate()} loading={estimating}>
                          {estimating ? "Calculating estimate…" : "Estimate print cost"}
                        </Button>
                      )}
                    </div>
                  ) : (
                    <p>
                      Quote <strong>{createdQuote.quote_number}</strong> submitted!{" "}
                      <Link href={`/quotes/${createdQuote.id}`}>View quote status</Link>
                    </p>
                  )}
                  {estimate?.id === savedConfig.id && (
                    <p>{estimate.total
                      ? `Estimated print cost ${formatPrice(estimate.total)} including any tax, before shipping. Request a quote for the final price.`
                      : "An automatic estimate is not available. Request a quote and we will work out the price."}</p>
                  )}
                </div>
              </Alert>
            )}

            <Button
              type="submit" size="lg" className="w-full" loading={submitting}
              variant={savedConfig ? "outline" : "default"} disabled={!modelFile || !options || uploading}
            >
              {submitting ? "Saving…" : "Save Configuration"}
            </Button>
            {!modelFile && <p className="text-center text-sm text-muted-foreground">Upload a model first.</p>}
          </Card>
        </form>
      </div>
    </div>
  );
}
