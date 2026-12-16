"use client";

import dynamic from "next/dynamic";
import { useRef, useState } from "react";
import { FallbackImage } from "@/components/media/FallbackImage";
import { Button, buttonVariants } from "@/components/ui/button";
import { Modal } from "@/components/ui/dialog";
import { icons } from "@/components/ui/icons";
import { useCanRun3D } from "@/hooks/useCanRun3D";
import { cn } from "@/lib/utils";
import { resolvePublicBackendUrl } from "@/services/api";
import type { Product } from "@/services/catalog";
import type { Turntable } from "@/three/turntable";
import { photoOf, type CardProduct, type CardVariant } from "./mapProduct";
import { MaterialView } from "./MaterialView";

// Only for a product with its own model file. three.js is downloaded when a visitor opens the view.
const ProductViewer3D = dynamic(() => import("./ProductViewer3D"), {
  ssr: false,
  loading: () => <p role="status" className="grid h-full place-items-center text-sm text-muted-foreground">Loading 3D view…</p>,
});

const STEP = 0.6; // radians for one press of an arrow

/** The pictures of a product and its 3D view. Both follow the chosen variant. */
export function ProductPhotos({ product, card, variant }: {
  product: Product;
  card: CardProduct;
  variant?: CardVariant;
}) {
  const zoom = useRef<HTMLDialogElement>(null);
  const turntable = useRef<Turntable | null>(null);
  // A picture picked by hand stays until another variant is chosen.
  const [picked, setPicked] = useState<{ media: number; variant?: number } | null>(null);
  const [wants3D, setWants3D] = useState(false);

  const { media } = product;
  const active = media.find((item) => item.id === picked?.media && picked.variant === variant?.id)
    ?? media.find((item) => item.variant_id === variant?.id && variant)
    ?? media.find((item) => item.is_primary) ?? media[0];
  const photo = photoOf(active) ?? card.photo;
  const alt = active?.alt_text || product.name;

  const glb = product.model_3d_url;
  const has3D = Boolean(glb || card.model);
  const can3D = useCanRun3D(has3D);
  // Without a photo the 3D view is the picture. A spool also has a flat drawing for devices without 3D.
  const show3D = photo ? wants3D && can3D : can3D || card.model !== null;

  const noPicture = <icons.noImage size={24} aria-hidden="true" />;
  return (
    <div className="space-y-3">
      <div className="relative grid aspect-square max-h-[38rem] w-full place-items-center overflow-hidden rounded-xl text-muted-foreground [background:var(--stage)]">
        {show3D ? (
          <div className="absolute inset-0">
            {glb && can3D ? <ProductViewer3D url={resolvePublicBackendUrl(glb)} name={product.name} /> : card.model && (
              <>
                <MaterialView card={card} variant={variant} drag viewRef={turntable} zoom={1.05} />
                <p className="absolute left-3 top-3 rounded-md bg-surface px-3 py-1 text-sm text-foreground">
                  Illustration, not the exact product
                </p>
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
          <button type="button" className="absolute inset-0 cursor-zoom-in" aria-label="Enlarge product image" onClick={() => zoom.current?.showModal()}>
            <FallbackImage
              src={photo.src} srcSet={photo.srcSet} sizes="(max-width: 1023px) 100vw, 50vw" alt={alt} fetchPriority="high"
              fallback={<icons.noImage size={24} className="mx-auto" aria-hidden="true" />}
              className={cn("h-full w-full", card.fillFrame ? "object-cover" : "object-contain p-4")}
            />
            <span className="absolute bottom-3 right-3 grid size-11 place-items-center rounded-md bg-surface text-foreground">
              <icons.zoomIn size={20} aria-hidden="true" />
            </span>
          </button>
        ) : noPicture}
      </div>

      {(media.length > 1 || (photo && can3D)) && (
        <div className="flex flex-wrap items-center gap-2">
          {media.length > 1 && media.map((item, index) => (
            <button
              key={item.id} type="button" aria-label={item.alt_text || `Product image ${index + 1}`}
              aria-pressed={!show3D && item.id === active?.id}
              onClick={() => { setPicked({ media: item.id, variant: variant?.id }); setWants3D(false); }}
              className="grid size-16 place-items-center overflow-hidden rounded-md border-2 border-transparent bg-muted text-muted-foreground aria-pressed:border-primary"
            >
              <FallbackImage src={resolvePublicBackendUrl(item.thumb_url || item.image_url)} alt="" fallback={<icons.noImage size={20} aria-hidden="true" />} className="h-full w-full object-cover" />
            </button>
          ))}
          {photo && can3D && (
            <Button variant={show3D ? "default" : "outline"} aria-pressed={show3D} onClick={() => setWants3D(!wants3D)}>
              <icons.view3d size={20} aria-hidden="true" /> View in 3D
            </Button>
          )}
        </div>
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
