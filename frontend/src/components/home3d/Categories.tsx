import { icons, type LucideIcon } from "@/components/ui/icons";
import Link from "next/link";
import { CategoryTileImage } from "@/components/storefront/CategoryTileImage";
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

/** The live categories. Staff choose which ones appear, and their 3D models, in Django admin. */
export function Categories({ id, title, items }: { id: string; title: string; items: StorefrontLink[] }) {
  return (
    <section className="store-width h3d-section" aria-labelledby={id}>
      <h2 id={id}>{title}</h2>
      <ul className="h3d-categories">
        {items.map((item) => {
          const model = builtInModel(item);
          const { Icon, ...view } = model ? VIEW[model] : { Icon: icons.category };
          const picture = (
            <>
              <Icon size={24} aria-hidden="true" />
              {item.image_url && <CategoryTileImage src={editorialImageUrl(item.image_url)} />}
            </>
          );
          return (
            <li key={item.href}>
              <Link href={item.href} className="h3d-category" data-turn>
                <div className="h3d-category-view">
                  {model || item.glb
                    ? <Turntable model={model} glb={item.glb} fallback={picture} {...view} />
                    : picture}
                </div>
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
