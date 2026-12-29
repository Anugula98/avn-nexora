"use client";

import dynamic from "next/dynamic";
import { useRef, useState } from "react";
import { FallbackImage } from "@/components/media/FallbackImage";
import { Button, buttonVariants } from "@/components/ui/button";
import { Modal } from "@/components/ui/dialog";
import { factIcons, icons } from "@/components/ui/icons";
import { useCanRun3D } from "@/hooks/useCanRun3D";
import { quickFacts } from "@/lib/productDetails";
import { cn } from "@/lib/utils";
import { resolvePublicBackendUrl } from "@/services/api";
import type { Turntable } from "@/three/turntable";
import { photoOf } from "./mapProduct";
import { MaterialView } from "./MaterialView";
import { useProductChoice } from "./ProductChoice";

// Only for a product with its own model file. three.js is downloaded when a visitor opens the view.
const ProductViewer3D = dynamic(() => import("./ProductViewer3D"), {
  ssr: false,
  loading: () => <p role="status" className="grid h-full place-items-center text-sm text-muted-foreground">Loading 3D view…</p>,
});

const STEP = 0.6; // radians for one press of an arrow
const roundButton =
  "absolute top-1/2 z-[1] -mt-6 grid size-12 place-items-center rounded-full border border-[#4d74ad] bg-[rgba(2,11,24,.82)] text-white hover:bg-[#0d2a47]";

/** The pictures of the chosen variant and its 3D view. */
export function ProductPhotos() {
  const { product, preview, card, look: variant, pictures } = useProductChoice();
  const zoom = useRef<HTMLDialogElement>(null);
  const turntable = useRef<Turntable | null>(null);
  // Kept when another colour is chosen: the close-up of red becomes the close-up of black.
  const [picked, setPicked] = useState(0);
  const [wants3D, setWants3D] = useState(false);
  const [closeUp, setCloseUp] = useState(false);

  const index = Math.min(picked, Math.max(0, pictures.length - 1));
  const active = pictures.at(index);
  // `card.photo` can be another colour's picture, so it only stands in when there is no gallery.
  const photo = photoOf(active) ?? (product.media.length ? null : card.photo);
  const alt = active?.alt_text || product.name;

  const glb = product.model_3d_url;
  const has3D = Boolean(glb || card.model);
  const can3D = useCanRun3D(has3D);
  // Without a photo the 3D view is the picture. A spool also has a flat drawing for devices without 3D.
  const show3D = photo ? wants3D && can3D : can3D || card.model !== null;

  function show(next: number) {
    setPicked((next + pictures.length) % pictures.length);
    setWants3D(false);
  }

  const thing = product.product_type === "filament" ? "spool" : "product";
  const facts = preview ? [] : quickFacts(product);
  return (
    // On the product page the picture is as high as the buying area beside it.
    <div className={cn("min-w-0", !preview && "flex flex-col bg-surface")}>
      <div className={cn("relative", preview ? "rounded-[1.125rem] bg-[linear-gradient(120deg,#17cdf4,#2a4d86_45%,#8a4dff)] p-0.5" : "flex-1")}>
        <div className={cn(
          "relative grid aspect-[6/5] w-full place-items-center overflow-hidden text-muted-foreground [background:var(--stage)]",
          preview ? "rounded-lg" : "wide:aspect-auto wide:h-full wide:min-h-[28rem]",
        )}>
          {show3D ? (
            <div className="absolute inset-0">
              {glb && can3D ? <ProductViewer3D url={resolvePublicBackendUrl(glb)} name={product.name} /> : card.model && (
                <>
                  <MaterialView card={card} variant={variant} drag viewRef={turntable} zoom={closeUp ? 1.9 : 1.05} />
                  <p className="absolute left-3 top-3 rounded-md bg-surface px-3 py-1 text-sm text-foreground">
                    Illustration, not the exact product
                  </p>
                  {can3D && !preview && (
                    <div role="group" aria-label="Size of the picture" className="absolute bottom-3 left-3 flex overflow-hidden rounded-button border border-border bg-surface text-foreground">
                      {([["Full view", false], ["Close-up", true]] as const).map(([label, close]) => (
                        <button
                          key={label} type="button" aria-pressed={closeUp === close} onClick={() => setCloseUp(close)}
                          className="min-h-11 px-4 text-[0.9375rem] font-semibold hover:bg-muted focus-visible:outline-offset-[-3px] aria-pressed:bg-selected aria-pressed:text-primary"
                        >
                          {label}
                        </button>
                      ))}
                    </div>
                  )}
                  {can3D && (
                    <div className="absolute bottom-3 right-3 flex gap-2">
                      {([["Rotate left", icons.left, -STEP], ["Rotate right", icons.right, STEP]] as const).map(([label, Icon, step]) => (
                        <button
                          key={label} type="button" aria-label={label} className={buttonVariants({ variant: "outline", size: "icon" })}
                          onClick={() => turntable.current?.turn(turntable.current.yaw + step)}
                        >
                          <Icon size={20} aria-hidden="true" />
                        </button>
                      ))}
                    </div>
                  )}
                </>
              )}
            </div>
          ) : photo ? (
            <>
              <button type="button" className="absolute inset-0 cursor-zoom-in focus-visible:outline-offset-[-4px]" aria-label="Enlarge product image" onClick={() => zoom.current?.showModal()}>
                <FallbackImage
                  src={photo.src} srcSet={photo.srcSet} sizes="(max-width: 900px) 100vw, 690px" alt={alt}
                  width={1200} height={1000} fetchPriority="high"
                  fallback={<icons.noImage size={24} className="mx-auto" aria-hidden="true" />}
                  className={cn("h-full w-full", card.fillFrame || active?.role === "lifestyle" ? "object-cover" : "object-contain")}
                />
              </button>
              {card.printed && active?.is_illustration && <span className="preview-tag">3D preview</span>}
            </>
          ) : <icons.noImage size={24} aria-hidden="true" />}
        </div>
        {!show3D && pictures.length > 1 && (
          <>
            <button type="button" aria-label="Previous picture" className={cn(roundButton, "left-4")} onClick={() => show(index - 1)}>
              <icons.left size={24} aria-hidden="true" />
            </button>
            <button type="button" aria-label="Next picture" className={cn(roundButton, "right-4")} onClick={() => show(index + 1)}>
              <icons.right size={24} aria-hidden="true" />
            </button>
          </>
        )}
      </div>

      {pictures.length > 1 && (
        <div role="group" aria-label="Pictures" className={cn("grid grid-cols-4", preview ? "mt-3 gap-3" : "gap-2 border-t border-border p-3")}>
          {pictures.map((item, at) => (
            <button
              key={item.id} type="button" aria-label={item.alt_text || `Picture ${at + 1}`}
              aria-pressed={!show3D && at === index} onClick={() => show(at)}
              className="grid aspect-[4/3] min-h-11 w-full place-items-center overflow-hidden rounded-button border-2 border-border bg-muted text-muted-foreground aria-pressed:border-primary"
            >
              <FallbackImage
                src={resolvePublicBackendUrl(item.thumb_url || item.image_url)} alt="" loading="lazy" decoding="async" width={300} height={225}
                fallback={<icons.noImage size={20} aria-hidden="true" />} className="h-full w-full object-cover"
              />
            </button>
          ))}
        </div>
      )}
      {photo && can3D && (
        <Button variant={show3D ? "default" : "outline"} className={preview ? "mt-3" : "m-3 self-start"} aria-pressed={show3D} onClick={() => setWants3D(!wants3D)}>
          <icons.view3d size={20} aria-hidden="true" /> View in 3D
        </Button>
      )}
      {!show3D && active?.is_illustration && (
        <p className={cn("text-sm text-muted-foreground", preview ? "mt-3" : "border-t border-border px-4 py-3")}>
          Pictures are 3D illustrations. The {thing} you receive may look different.
        </p>
      )}

      {facts.length > 0 && (
        <ul aria-label="Quick facts" className="flex flex-wrap gap-px border-t border-border bg-border">
          {facts.map((fact) => {
            const Icon = fact.code === "max_print_speed" ? factIcons.speed! : factIcons.heat!;
            return (
              <li key={fact.code} className="min-w-0 flex-[1_0_calc(50%-1px)] wide:flex-[1_0_0%]">
                <a href={`#${fact.section}`} className="block h-full bg-surface px-4 py-3.5 hover:bg-muted focus-visible:outline-offset-[-3px]">
                  <span className="flex items-center gap-1.5 text-sm text-muted-foreground">
                    <Icon size={16} className="shrink-0 text-primary" aria-hidden="true" />{fact.name}
                  </span>
                  <strong className="mt-0.5 block font-display text-lg font-bold tracking-[-0.02em]">{fact.value}</strong>
                </a>
              </li>
            );
          })}
        </ul>
      )}

      {photo && (
        <Modal ref={zoom} title={product.name} closeLabel="Close enlarged image">
          <FallbackImage
            src={active ? resolvePublicBackendUrl(active.image_url) : photo.src} alt={alt} loading="lazy"
            fallback={<p className="p-8 text-center text-sm text-muted-foreground">This picture is not available right now.</p>}
            className="max-h-[72vh] w-full object-contain"
          />
        </Modal>
      )}
    </div>
  );
}
