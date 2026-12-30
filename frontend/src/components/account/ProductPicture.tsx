import { SpoolPicture } from "@/components/catalog/SpoolPicture";
import { icons, productTypeIcons } from "@/components/ui/icons";
import { cn } from "@/lib/utils";
import { Picture } from "./Picture";

/** The square at the start of a product: its picture, a filament without one as a spool in its colour, or an icon. */
export function ProductPicture({ src, type = "", colour, small = false }: { src?: string; type?: string; colour?: string; small?: boolean }) {
  if (!src && type === "filament" && colour) {
    return (
      <span className={cn(small ? "size-12" : "size-20", "grid shrink-0 place-items-center overflow-hidden rounded-md bg-muted")}>
        <SpoolPicture colour={colour} />
      </span>
    );
  }
  return <Picture src={src} icon={productTypeIcons[type] ?? icons.orders} small={small} />;
}
