"use client";

import { useCallback, useEffect, useMemo, useState, type DragEvent, type FormEvent, type ReactNode } from "react";
import Link from "next/link";
import dynamic from "next/dynamic";
import { segment, segments } from "@/components/three/segments";
import { Alert } from "@/components/ui/alert";
import { statusLabel } from "@/components/ui/badge";
import { Button, buttonVariants } from "@/components/ui/button";
import { Checkbox } from "@/components/ui/checkbox";
import { Field } from "@/components/ui/field";
import { icons } from "@/components/ui/icons";
import { Input } from "@/components/ui/input";
import { QuantityStepper } from "@/components/ui/quantity-stepper";
import { Select } from "@/components/ui/select";
import { Skeleton } from "@/components/ui/skeleton";
import { useSignedIn } from "@/hooks/useSignedIn";
import { formatPrice } from "@/lib/price";
import { aboutGrams, estimateGrams, firstChoices, keepRequest, resolveChoices, takeRequest, type PrintChoices } from "@/lib/printChoices";
import { loadSamplePart, type SamplePart } from "@/lib/three/samplePart";
import { useHydrated } from "@/hooks/useHydrated";
import { cn } from "@/lib/utils";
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
  type ModelFileDto,
  type PrintOptionsResponse,
  uploadFileToSignedUrl,
} from "@/services/printing";
import { Chips, OptionGroup } from "./PrintOptions";

const ModelViewer3D = dynamic(() => import("./ModelViewer3D").then((module) => module.ModelViewer3D), {
  ssr: false,
  loading: () => (
    <div className="pg-box pg-stage pg-canvas grid place-items-center">
      <p role="status" className="text-muted-foreground">Loading the model viewer…</p>
    </div>
  ),
});

const STEPS = ["Upload", "Print options", "Request a price"];
const NEXT = [
  { icon: icons.filters, title: "We check your model", text: "An engineer looks at size, thin walls and supports, and writes to you if something needs to change." },
  { icon: icons.quotations, title: "You get a quotation", text: "See the price under My Quotations. Accept it and pay online, or ask for a change." },
  { icon: icons.delivery, title: "We print and send it", text: "Follow your order from your account until it arrives." },
];
const number = new Intl.NumberFormat("en-IN");
const reason = (error: unknown, otherwise: string) => (error instanceof Error && error.message ? error.message : otherwise);

/** The button that opens the file chooser. */
function FilePicker({ className, busy, onFile, children }: {
  className: string; busy: boolean; onFile: (file: File) => void; children: ReactNode;
}) {
  const hydrated = useHydrated(); // a file chosen before this would be lost
  return (
    <label className={className}>
      {children}
      <input
        id="model-file-input" type="file" accept=".stl,.3mf,.obj,.step,.stp" disabled={busy || !hydrated} className="sr-only"
        onChange={(event) => {
          const file = event.target.files?.[0];
          if (file) onFile(file);
          event.target.value = ""; // the same file can be chosen again after it was changed
        }}
      />
    </label>
  );
}

export function PrintConfigurator() {
  const [options, setOptions] = useState<PrintOptionsResponse | null>(null);
  const [optionsError, setOptionsError] = useState("");
  const [modelFile, setModelFile] = useState<ModelFileDto | null>(null);
  const [signedUrl, setSignedUrl] = useState<string | null>(null);
  const [sample, setSample] = useState<SamplePart | null>(null);
  const [uploading, setUploading] = useState("");
  const [uploadError, setUploadError] = useState("");
  const [over, setOver] = useState(false);
  const [choices, setChoices] = useState<PrintChoices>(firstChoices);
  const [scaleUnit, setScaleUnit] = useState<"percent" | "mm">("percent");
  const [printerId, setPrinterId] = useState(0);
  const [busy, setBusy] = useState<"quote" | "estimate" | "">("");
  const [submitError, setSubmitError] = useState("");
  const [mayPrint, setMayPrint] = useState(false);
  const [signInFirst, setSignInFirst] = useState(false);
  const [quote, setQuote] = useState<QuoteRequestDto | null>(null);
  const [estimate, setEstimate] = useState<{ total?: string } | null>(null);
  const signedIn = useSignedIn();

  const loadOptions = useCallback(() => {
    getPrintOptions().then(
      (answer) => { setOptions(answer); setOptionsError(""); },
      (error) => setOptionsError(reason(error, "Could not load the print options.")),
    );
  }, []);
  useEffect(loadOptions, [loadOptions]);

  const showModel = useCallback(async (file: ModelFileDto) => {
    setModelFile(file);
    if (file.format !== "step") setSignedUrl(await getModelDownloadUrl(file.id));
  }, []);

  // Back from signing in: the same model and the same choices.
  useEffect(() => {
    const saved = takeRequest();
    if (!saved) return;
    getModelFile(saved.fileId).then(
      (file) => { setChoices(saved.choices); return showModel(file); },
    ).catch(() => undefined); // the file is gone: the page starts empty
  }, [showModel]);

  // Ask again until the size and the volume are known.
  useEffect(() => {
    if (!modelFile || modelFile.manual_review_required || modelFile.analysis_status !== "pending") return;
    const timer = setInterval(() => {
      getModelFile(modelFile.id).then(setModelFile, () => undefined);
    }, 2000);
    return () => clearInterval(timer);
  }, [modelFile]);

  const { materials, colors, layers, infills, finishes, deliveries, chosen, complete } = resolveChoices(options, choices);
  const { scalePercent, quantity } = choices;

  /** Any change makes the last answer out of date. */
  function choose(change: Partial<PrintChoices>) {
    setChoices((now) => ({ ...now, ...change }));
    setQuote(null);
    setEstimate(null);
    setSubmitError("");
  }

  const baseDims = useMemo(() => {
    if (!sample) return modelFile?.analysis_result?.bounding_box_mm;
    const { x, y, z } = sample.model.size;
    return { x: Number(x.toFixed(1)), y: Number(y.toFixed(1)), z: Number(z.toFixed(1)) };
  }, [sample, modelFile]);
  const scaledDims = useMemo(() => computeScaledDimensions(baseDims, scalePercent), [baseDims, scalePercent]);
  const printers = options?.printers ?? [];
  const printer = printers.find((item) => item.id === printerId) ?? null;
  const fitsAnyPrinter = checkFitsAnyPrinter(scaledDims, printers);

  const warnings = sample ? [] : [...(modelFile?.analysis_result?.warnings ?? [])];
  if (scaledDims && !fitsAnyPrinter && !warnings.some((text) => text.toLowerCase().includes("build volume"))) {
    warnings.push("At this scale, the model exceeds the build volume of all registered printers.");
  }

  const volumeCm3 = sample?.volumeCm3 ?? modelFile?.analysis_result?.volume_cm3;
  const triangles = sample?.triangles ?? modelFile?.analysis_result?.triangle_count;
  const grams = estimateGrams({
    volumeCm3, scalePercent, density: chosen.material?.density_g_cm3, infillPercent: chosen.infill?.percentage,
  });
  const shown = !!sample || !!modelFile;
  const facts = [
    { name: "Size", value: scaledDims && `${scaledDims.x} × ${scaledDims.y} × ${scaledDims.z} mm` },
    { name: "Volume", value: volumeCm3 ? `${(volumeCm3 * (scalePercent / 100) ** 3).toFixed(1)} cm³` : null },
    { name: "Triangles", value: triangles ? number.format(triangles) : null },
    { name: "Estimated weight", value: shown && grams ? aboutGrams(grams) : null },
  ];

  async function handleFile(file: File) {
    setUploading(file.name);
    setUploadError("");
    setModelFile(null);
    setSignedUrl(null);
    setSample(null);
    choose({ scalePercent: 100 });
    try {
      const init = await initModelUpload(file);
      await uploadFileToSignedUrl(init.upload_url, file);
      await showModel(await completeModelUpload(init.file.id));
    } catch (error) {
      setUploadError(reason(error, "Could not upload the file. Try again."));
    } finally {
      setUploading("");
    }
  }

  async function showSample() {
    setUploadError("");
    try {
      setSample(await loadSamplePart());
      choose({ scalePercent: 100 });
    } catch {
      setUploadError("Could not open the sample part. Check your connection and try again.");
    }
  }

  function saveChoices() {
    const { material, color, layer, infill, finish, delivery } = chosen;
    if (!modelFile || !material || !color || !layer || !infill || !finish || !delivery) throw new Error("Choose every print option first.");
    return configureModelFile(modelFile.id, {
      material_id: material.id, color_id: color.id, layer_height_id: layer.id, infill_id: infill.id,
      finish_id: finish.id, delivery_option_id: delivery.id,
      supports_enabled: material.supports_allowed && choices.supports,
      quantity, scale_percent: scalePercent, notes: choices.notes,
    });
  }

  async function handleQuote(event: FormEvent) {
    event.preventDefault();
    if (!modelFile) return;
    setSubmitError("");
    if (signedIn === false) return setSignInFirst(true);
    if (!mayPrint) return setSubmitError("Tick the box to confirm that we may print this file.");
    setBusy("quote");
    try {
      const saved = await saveChoices();
      setQuote(await submitQuoteRequest(saved.id, choices.notes));
    } catch (error) {
      if (error instanceof ApiError && [401, 403].includes(error.status)) setSignInFirst(true);
      else setSubmitError(reason(error, "Could not send the request. Try again."));
    } finally {
      setBusy("");
    }
  }

  async function handleEstimate() {
    setSubmitError("");
    setEstimate(null);
    setBusy("estimate");
    try {
      const saved = await saveChoices();
      setEstimate(await estimateSavedPrint(saved.id).then(({ breakdown }) => ({ total: breakdown.total_inr }), () => ({})));
    } catch (error) {
      setSubmitError(reason(error, "Could not work out an estimate. Try again."));
    } finally {
      setBusy("");
    }
  }

  function setWidth(value: string) {
    const width = Number(value);
    if (!baseDims || baseDims.x <= 0 || !Number.isFinite(width) || width <= 0) return;
    choose({ scalePercent: Math.max(5, Math.min(5000, Number(((width / baseDims.x) * 100).toFixed(2)))) });
  }

  const currentStep = quote ? 3 : modelFile || sample ? 1 : 0;
  const summary = [
    chosen.material && `${quantity} × ${chosen.material.name}`,
    chosen.color?.name.toLowerCase(),
    chosen.layer?.label,
    chosen.infill && `${chosen.infill.label}${/infill/i.test(chosen.infill.label) ? "" : " infill"}`,
  ].filter(Boolean).join(", ");

  return (
    <>
      <div className="pg-print-top">
        <div>
          <h1>Custom 3D Printing</h1>
          <p className="pg-lead mt-3 !max-w-[38.75rem]">Upload your model, choose how it is printed, and ask for a price. You pay only after you accept our quotation.</p>
        </div>
        <ol className="pg-steps" aria-label="Custom print progress">
          {STEPS.map((step, index) => (
            <li key={step} data-state={index < currentStep ? "done" : index === currentStep ? "now" : undefined} aria-current={index === currentStep ? "step" : undefined}>
              <span>{index < currentStep ? <icons.check size={20} aria-label="Done" /> : index + 1}</span>
              {step}
            </li>
          ))}
        </ol>
      </div>

      <div className="pg-work">
        <div className="pg-view">
          {shown ? (
            <ModelViewer3D
              key={sample ? "sample" : modelFile?.id}
              signedUrl={signedUrl} format={modelFile?.format ?? null} sample={sample}
              fileName={sample ? "sample-flange.stl" : modelFile?.original_name}
              scalePercent={scalePercent} colorHex={chosen.color?.hex_code ?? ""} colorName={chosen.color?.name}
              layerMm={Number(chosen.layer?.height_mm ?? 0)} infill={(chosen.infill?.percentage ?? 20) / 100}
              dimensionsMm={scaledDims} fitsAnyPrinter={fitsAnyPrinter} printer={printer}
              action={<FilePicker className="pg-tool" busy={!!uploading} onFile={handleFile}>Change file</FilePicker>}
            />
          ) : (
            <section
              aria-label="3D model preview" className="pg-box pg-stage"
              onDragOver={(event: DragEvent) => { event.preventDefault(); setOver(true); }}
              onDragLeave={(event: DragEvent) => { if (!event.currentTarget.contains(event.relatedTarget as Node | null)) setOver(false); }}
              onDrop={(event: DragEvent) => {
                event.preventDefault();
                setOver(false);
                const file = event.dataTransfer.files[0];
                if (file && !uploading) void handleFile(file);
              }}
            >
              <div className="pg-drop" data-over={over}>
                <span className="pg-drop-icon">
                  {uploading ? <icons.loading size={24} className="animate-spin" aria-hidden="true" /> : <icons.customPrint size={24} aria-hidden="true" />}
                </span>
                <h2>{uploading ? "Uploading your file" : "Drop your 3D file here"}</h2>
                <p className="max-w-[25rem] break-words text-muted-foreground" role={uploading ? "status" : undefined}>
                  {uploading || "STL, 3MF and OBJ files open in 3D. Our engineers check STEP files by hand."}
                </p>
                {uploadError && <Alert className="text-left">{uploadError}</Alert>}
                <FilePicker
                  busy={!!uploading} onFile={handleFile}
                  className={buttonVariants({ size: "lg", variant: "cart", className: cn("cursor-pointer has-[:focus-visible]:outline has-[:focus-visible]:outline-2 has-[:focus-visible]:outline-offset-2 has-[:focus-visible]:outline-primary", uploading && "opacity-60") })}
                >
                  {uploading ? "Uploading…" : "Choose 3D file"}
                </FilePicker>
                {!uploading && <button type="button" className="pg-link min-h-11" onClick={() => void showSample()}>Try our sample part</button>}
              </div>
            </section>
          )}

          <dl className="pg-facts">
            {facts.map((fact) => <div key={fact.name}><dt>{fact.name}</dt><dd>{fact.value || "–"}</dd></div>)}
          </dl>
          {modelFile && (
            <p className="text-sm text-muted-foreground">
              {modelFile.format.toUpperCase()} file. {modelFile.manual_review_required ? "An engineer will check it by hand." : `Analysis: ${statusLabel(modelFile.analysis_status)}`}
            </p>
          )}
          {!!warnings.length && (
            <Alert tone="warning">
              <ul aria-label="Model analysis warnings" className="space-y-1">{warnings.map((text) => <li key={text}>{text}</li>)}</ul>
            </Alert>
          )}
          {modelFile?.analysis_error && <Alert>{modelFile.analysis_error}</Alert>}

          {baseDims && (
            <details className="pg-more pg-form">
              <summary>Change the size<icons.down size={20} aria-hidden="true" /></summary>
              <div>
                <div role="group" aria-label="Set the size by" className={cn(segments, "justify-self-start")}>
                  <button type="button" aria-pressed={scaleUnit === "percent"} onClick={() => setScaleUnit("percent")} className={segment(scaleUnit === "percent")}>Percent (%)</button>
                  <button type="button" aria-pressed={scaleUnit === "mm"} onClick={() => setScaleUnit("mm")} className={segment(scaleUnit === "mm")}>Width (mm)</button>
                </div>
                <input
                  type="range" aria-label="Scale slider (percent)" min={5} max={Math.max(300, Math.ceil(scalePercent))} value={scalePercent}
                  onChange={(event) => choose({ scalePercent: Number(event.target.value) })} className="h-11 w-full cursor-pointer accent-primary"
                />
                {scaleUnit === "percent" ? (
                  <Field label="Scale (%)">
                    <Input
                      type="number" inputMode="numeric" min={5} max={5000} step={1} value={scalePercent}
                      onChange={(event) => choose({ scalePercent: Math.min(5000, Math.max(5, Number(event.target.value) || 100)) })}
                    />
                  </Field>
                ) : (
                  <Field label="Target width X (mm)">
                    <Input type="number" inputMode="decimal" min={1} step={0.5} value={scaledDims?.x ?? baseDims.x} onChange={(event) => setWidth(event.target.value)} />
                  </Field>
                )}
                {!!printers.length && (
                  <Field label="Compare with the print area of">
                    <Select value={printer?.id ?? 0} onChange={(event) => setPrinterId(Number(event.target.value))}>
                      <option value={0}>Do not show</option>
                      {printers.map((item) => (
                        <option key={item.id} value={item.id}>{item.name} ({item.build_volume_x_mm} × {item.build_volume_y_mm} × {item.build_volume_z_mm} mm)</option>
                      ))}
                    </Select>
                  </Field>
                )}
              </div>
            </details>
          )}

          <section className="pg-next" aria-labelledby="print-next">
            <h2 id="print-next" className="pg-small">What happens next</h2>
            <ol>
              {NEXT.map(({ icon: Icon, title, text }) => (
                <li key={title}><Icon size={24} aria-hidden="true" /><div><h3>{title}</h3><p className="mt-1 text-muted-foreground">{text}</p></div></li>
              ))}
            </ol>
          </section>
        </div>

        <form onSubmit={handleQuote} aria-label="Print options" className="pg-box pg-options pg-form">
          <h2 className="pg-small">Print options</h2>
          {optionsError ? (
            <Alert>
              <p>{optionsError}</p>
              <Button type="button" variant="outline" className="mt-3" onClick={() => { setOptionsError(""); loadOptions(); }}>Try again</Button>
            </Alert>
          ) : !options ? (
            <div role="status" className="grid gap-4">
              <p className="text-muted-foreground">Loading the print options…</p>
              {[0, 1, 2].map((row) => <Skeleton key={row} className="h-20" />)}
            </div>
          ) : !materials.length ? (
            <Alert tone="info">
              The print options are not ready yet. <Link href="/support">Write to us</Link> with your model and we will help you.
            </Alert>
          ) : (
            <>
              <OptionGroup name="Material">
                <Chips
                  selected={chosen.material!.id} onSelect={(materialId) => choose({ materialId })}
                  items={materials.map((item) => ({ id: item.id, label: item.name, note: item.note }))}
                />
                {chosen.material!.description && <p className="mt-2 text-sm text-muted-foreground">{chosen.material!.description}</p>}
              </OptionGroup>
              {!!colors.length && (
                <OptionGroup name="Colour" value={chosen.color?.name}>
                  <div className="pg-colours">
                    {colors.map((item) => (
                      <button
                        key={item.id} type="button" aria-label={item.name} title={item.name}
                        aria-pressed={item.id === chosen.color?.id} onClick={() => choose({ colorId: item.id })}
                      >
                        <span style={{ backgroundColor: item.hex_code }} />
                      </button>
                    ))}
                  </div>
                </OptionGroup>
              )}
              {!!layers.length && (
                <OptionGroup name="Layer height">
                  <Chips items={layers} selected={chosen.layer!.id} onSelect={(layerHeightId) => choose({ layerHeightId })} />
                </OptionGroup>
              )}
              {!!infills.length && (
                <OptionGroup name="Infill">
                  <Chips items={infills} selected={chosen.infill!.id} onSelect={(infillId) => choose({ infillId })} />
                </OptionGroup>
              )}
              <div className="grid grid-cols-2 gap-4">
                <Field label="Finishing">
                  <Select value={chosen.finish?.id ?? 0} onChange={(event) => choose({ finishId: Number(event.target.value) })} required>
                    {finishes.map((item) => <option key={item.id} value={item.id}>{item.name}</option>)}
                  </Select>
                </Field>
                <Field label="Delivery">
                  <Select value={chosen.delivery?.id ?? 0} onChange={(event) => choose({ deliveryOptionId: Number(event.target.value) })} required>
                    {deliveries.map((item) => (
                      <option key={item.id} value={item.id}>{item.name}{item.estimated_days_label ? ` (${item.estimated_days_label})` : ""}</option>
                    ))}
                  </Select>
                </Field>
              </div>
              {chosen.material!.supports_allowed && (
                <Checkbox checked={choices.supports} onChange={(event) => choose({ supports: event.target.checked })}>Include supports</Checkbox>
              )}
              <div className="pg-quantity">
                <div>
                  <p className="pg-option-name" aria-hidden="true">Quantity</p>
                  <QuantityStepper label="Quantity" value={quantity} max={1000} onChange={(next) => choose({ quantity: next })} className="w-full justify-between" />
                </div>
                <Field label="Notes (optional)">
                  <Input value={choices.notes} maxLength={500} onChange={(event) => choose({ notes: event.target.value })} placeholder="Which side faces up, or how exact it must be" />
                </Field>
              </div>
              {!complete && (
                <Alert tone="info">Some options for {chosen.material!.name} are not ready yet. Choose another material, or <Link href="/support">write to us</Link>.</Alert>
              )}
            </>
          )}

          <div className="grid gap-3 border-t border-border pt-5">
            <p>
              <strong className="font-semibold">{!shown ? "No model yet" : summary || "Choose the print options"}</strong>
              <span className="block text-muted-foreground">
                {!shown ? "Upload a model to ask for a price."
                  : sample ? "This is our sample part. Upload your own model to ask for a price."
                    : grams ? `${aboutGrams(grams * quantity)} of filament in all` : "We work out the weight when we check your model."}
              </span>
            </p>
            {modelFile && !quote && (
              <Checkbox checked={mayPrint} onChange={(event) => { setMayPrint(event.target.checked); setSubmitError(""); }}>
                I am 18 or older. I own this design or may have it printed, and it is not something you <Link href="/legal/terms" target="_blank" className="underline">do not print</Link>.
              </Checkbox>
            )}
            {submitError && <Alert>{submitError}</Alert>}
            {signInFirst && modelFile && (
              <Alert tone="info">
                <Link href="/login?next=/custom-print" onClick={() => keepRequest({ fileId: modelFile.id, choices })}>Sign in</Link> to ask for a price. Your model and your choices stay here.
              </Alert>
            )}
            {quote ? (
              <Alert tone="success">
                Quotation <strong>{quote.quote_number}</strong> requested. We will check your model and send you a price.{" "}
                <Link href={`/quotes/${quote.id}`}>See your quotation</Link>
              </Alert>
            ) : (
              <Button type="submit" size="lg" variant="cart" className="w-full" loading={busy === "quote"} disabled={!modelFile || !complete || !!busy}>
                {busy === "quote" ? "Sending your request…" : modelFile ? "Request a quotation" : "Upload a model first"}
              </Button>
            )}
            {modelFile && !modelFile.manual_review_required && complete && !quote && (
              <Button type="button" variant="outline" loading={busy === "estimate"} disabled={!!busy} onClick={() => void handleEstimate()}>
                {busy === "estimate" ? "Working it out…" : "Estimate the print cost"}
              </Button>
            )}
            {estimate && (
              <p role="status">
                {estimate.total
                  ? `Estimated print cost ${formatPrice(estimate.total)} including any tax, before shipping. Request a quotation for the final price.`
                  : "An automatic estimate is not available. Request a quotation and we will work out the price."}
              </p>
            )}
            <p className="text-center text-sm text-muted-foreground">Free to ask. We reply with a price before you pay.</p>
          </div>
        </form>
      </div>
    </>
  );
}
