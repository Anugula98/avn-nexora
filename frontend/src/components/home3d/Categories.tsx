"use client";

import Link from "next/link";
import { useState } from "react";
import { faceMouse, reducedMotion } from "@/components/layout/MenuCard";
import { FallbackImage } from "@/components/media/FallbackImage";
import { icons, type LucideIcon } from "@/components/ui/icons";
import { editorialImageUrl, type CategoryModel, type StorefrontLink } from "@/services/storefront";
import { Turntable } from "@/components/three/Turntable";

/** Icon and camera position for each built-in model in three/models.js. */
const VIEW: Record<CategoryModel, { Icon: LucideIcon; angle: number; elevation: number; zoom: number }> = {
  printer: { Icon: icons.printers, angle: -0.45, elevation: 0.24, zoom: 1.3 },
  spools: { Icon: icons.filaments, angle: -0.35, elevation: 0.16, zoom: 1.28 },
  resin: { Icon: icons.resins, angle: 0, elevation: 0.16, zoom: 1.08 },
  scanner: { Icon: icons.scanners, angle: -0.4, elevation: 0.12, zoom: 1.14 },
  hotend: { Icon: icons.spareParts, angle: 0.35, elevation: 0.14, zoom: 1.04 },
  accessories: { Icon: icons.accessories, angle: -0.25, elevation: 0.6, zoom: 1.35 },
  services: { Icon: icons.customPrint, angle: 0, elevation: 0.34, zoom: 1.3 },
};

/** The built-in model set for a category in Django admin, if this version of the shop can draw it. */
export function builtInModel(link: StorefrontLink): CategoryModel | undefined {
  return link.model && Object.hasOwn(VIEW, link.model) ? link.model as CategoryModel : undefined;
}

/** The category's own picture, else its menu picture, else nothing: a card with only text. */
function CategoryPicture({ item, turns }: { item: StorefrontLink; turns: boolean }) {
  const [turned, setTurned] = useState(false);
  const menu = item.menu_image ? (
    <span className="h3d-category-still" data-turns={turned || undefined}>
      <FallbackImage src={item.menu_image} alt="" width={440} height={396} loading="lazy" decoding="async" />
      {turns && item.menu_turntable && (
        // eslint-disable-next-line @next/next/no-img-element
        <img data-strip src={item.menu_turntable} alt="" onLoad={() => setTurned(true)} onError={() => setTurned(false)} />
      )}
    </span>
  ) : null;
  const own = item.picture || item.image_url;
  return own
    ? <FallbackImage className="h3d-category-photo" src={editorialImageUrl(own)} alt="" loading="lazy" decoding="async" fallback={menu} />
    : menu;
}

/** The live categories. Staff choose which ones appear, and their pictures, in Django admin. */
export function Categories({ id, title, items }: { id: string; title: string; items: StorefrontLink[] }) {
  // The strips of 11 angles are downloaded when a mouse first reaches the cards.
  const [turns, setTurns] = useState(false);
  return (
    <section className="store-width h3d-section" aria-labelledby={id}>
      <h2 id={id}>{title}</h2>
      <ul
        className="h3d-categories"
        onPointerMove={(event) => {
          if (event.pointerType !== "mouse" || reducedMotion()) return;
          setTurns(true);
          faceMouse(event.currentTarget, event.clientX);
        }}
      >
        {items.map((item) => {
          const model = builtInModel(item);
          const { Icon, ...view } = model ? VIEW[model] : { Icon: icons.category };
          const hasPicture = item.picture || item.image_url || item.menu_image;
          const picture = <CategoryPicture item={item} turns={turns} />;
          return (
            <li key={item.href}>
              <Link href={item.href} className="h3d-category" data-turn>
                {model || item.glb ? (
                  <span className="h3d-category-view">
                    <Turntable
                      model={model} glb={item.glb} {...view}
                      fallback={hasPicture ? picture : <Icon size={24} aria-hidden="true" />}
                    />
                  </span>
                ) : hasPicture && <span className="h3d-category-view">{picture}</span>}
                <div className="h3d-category-text">
                  <h3>{item.label}</h3>
                  {item.description && <p>{item.description}</p>}
                </div>
              </Link>
            </li>
          );
        })}
      </ul>
    </section>
  );
}
