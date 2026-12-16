"use client";

import { icons } from "@/components/ui/icons";
import Link from "next/link";
import { useCallback, useEffect, useRef, useState } from "react";
import type { BufferGeometry } from "three";
import { useCanRun3D } from "@/hooks/useCanRun3D";
import { useHydrated } from "@/hooks/useHydrated";
import { useInView } from "@/hooks/useInView";
import type { StorefrontLink } from "@/services/storefront";
import type { Measurements } from "@/three/stl";
import type { Turntable as View } from "@/three/turntable";
import { Swatches } from "@/components/ui/swatches";
import { Turntable } from "@/components/three/Turntable";

const COLOURS = [
  { key: "Orange", name: "Orange", hex: "#f08a24" },
  { key: "Sky blue", name: "Sky blue", hex: "#35b8d8" },
  { key: "Red", name: "Red", hex: "#d3262f" },
  { key: "White", name: "White", hex: "#f1f3f4" },
  { key: "Grey", name: "Grey", hex: "#555d64" },
];
const MAX_MB = 10; // The custom print page accepts files up to this size by default.
const PLA = 1.24; // g per cm3
const SAMPLE = "Sample flange";
const mm = (value: number) => (value >= 100 ? value.toFixed(0) : value.toFixed(1));

type StlTools = typeof import("@/three/stl");

export function ModelStudio({ servicesTitle, services }: { servicesTitle?: string; services: StorefrontLink[] }) {
  const section = useRef<HTMLElement>(null);
  const input = useRef<HTMLInputElement>(null);
  const view = useRef<View | null>(null);
  const tools = useRef<StlTools | null>(null);
  const geometry = useRef<BufferGeometry | null>(null);
  const hex = useRef(COLOURS[0].hex);
  const inView = useInView(section, "300px");
  const [near, setNear] = useState(false);
  if (inView && !near) setNear(true);
  const can3D = useCanRun3D(near);
  const hydrated = useHydrated();
  const [colour, setColour] = useState(COLOURS[0]);
  const [model, setModel] = useState<{ name: string; size: Measurements } | null>(null);
  const [error, setError] = useState("");
  const [over, setOver] = useState(false);

  useEffect(() => { hex.current = colour.hex; }, [colour]);

  const show = useCallback((name: string, shape: BufferGeometry, stl: StlTools) => {
    const size = stl.measure(shape);
    geometry.current = shape;
    view.current?.replace(() => stl.stlModel(shape, hex.current));
    setModel({ name, size });
  }, []);

  // Where 3D does not run, three.js is downloaded only when a file is opened.
  useEffect(() => {
    if (!can3D) return;
    let gone = false;
    import("@/three/stl").then((stl) => {
      if (gone || tools.current) return;
      tools.current = stl;
      show(SAMPLE, stl.sampleFlange(), stl);
    }).catch(() => {});
    return () => { gone = true; };
  }, [can3D, show]);

  const create = useCallback(() => tools.current!.stlModel(geometry.current!, hex.current), []);

  async function open(file?: File) {
    if (!file) return;
    setError("");
    if (!/\.stl$/i.test(file.name)) {
      setError("That is not an STL file. Export your model as .stl and choose it again.");
      return;
    }
    if (file.size > MAX_MB * 1024 * 1024) {
      setError(`That file is over ${MAX_MB} MB. Reduce the mesh and choose it again.`);
      return;
    }
    try {
      const stl = await import("@/three/stl");
      tools.current = stl;
      show(file.name, stl.parseStl(await file.arrayBuffer()), stl);
    } catch {
      setError("This STL file could not be read. Export it again from your CAD tool.");
    }
  }

  const details = [
    ["Model", model?.name],
    ["Size", model && `${mm(model.size.x)} × ${mm(model.size.y)} × ${mm(model.size.z)} mm`],
    ["Volume", model && `${model.size.cm3.toFixed(1)} cm³`],
    ["Weight in solid PLA", model && `${(model.size.cm3 * PLA).toFixed(0)} g`],
  ];

  return (
    <section ref={section} className="h3d-studio" id="studio" aria-labelledby="studio-title">
      <div className="store-width h3d-studio-grid">
        <div
          className="h3d-studio-view" data-turn data-over={over}
          onDragOver={(event) => { event.preventDefault(); setOver(true); }}
          onDragLeave={() => setOver(false)}
          onDrop={(event) => { event.preventDefault(); setOver(false); void open(event.dataTransfer.files[0]); }}
        >
          {can3D && model ? (
            <>
              <Turntable
                viewRef={view} create={create} colour={colour.hex} angle={0.5} elevation={0.5}
                // Further away for a visitor's file: it can have any shape, and must fit whole.
                zoom={model.name === SAMPLE ? 1.15 : 0.88}
                label={`3D preview of ${model.name}`} fallback={<icons.model size={24} aria-hidden="true" />}
              />
              <Swatches
                label="Preview colour" items={COLOURS} selected={colour.key}
                onSelect={(key) => setColour(COLOURS.find((item) => item.key === key) ?? COLOURS[0])}
              />
            </>
          ) : <icons.model size={24} aria-hidden="true" />}
        </div>
        <div className="h3d-studio-copy">
          <h2 id="studio-title">See your part before you print it</h2>
          <p>Open an STL file to check its size and volume. It stays on your device until you ask for a quote.</p>
          <input
            ref={input} type="file" accept=".stl" hidden aria-label="STL file"
            onChange={(event) => { void open(event.target.files?.[0]); event.target.value = ""; }}
          />
          <div className="h3d-actions">
            <button type="button" className="h3d-button h3d-primary" disabled={!hydrated} onClick={() => input.current?.click()}>
              <icons.customPrint size={20} aria-hidden="true" />Open an STL file
            </button>
            <Link className="h3d-button" href="/custom-print">Request a quote</Link>
          </div>
          <p className="h3d-error" role="alert">{error}</p>
          <dl>
            {details.map(([term, value]) => <div key={term}><dt>{term}</dt><dd>{value || "–"}</dd></div>)}
          </dl>
        </div>
        {services.length > 0 && (
          <div className="h3d-routes">
            {servicesTitle && <h2>{servicesTitle}</h2>}
            <ul>
              {services.map((service) => (
                <li key={service.href}>
                  <Link href={service.href}>
                    <h3>{service.label}</h3>
                    {service.description && <p>{service.description}</p>}
                  </Link>
                </li>
              ))}
            </ul>
          </div>
        )}
      </div>
    </section>
  );
}
