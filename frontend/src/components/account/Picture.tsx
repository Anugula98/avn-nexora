import { FallbackImage } from "@/components/media/FallbackImage";
import type { LucideIcon } from "@/components/ui/icons";
import { cn } from "@/lib/utils";
import { resolvePublicBackendUrl } from "@/services/api";

/** The square at the start of a record: its picture, or an icon without one. `more` counts the other items. */
export function Picture({ src, icon: Icon, more = 0, small = false }: { src?: string; icon: LucideIcon; more?: number; small?: boolean }) {
  const icon = <Icon size={24} className="text-primary" aria-hidden="true" />;
  return (
    <span className={cn(small ? "size-12" : "size-20", "relative grid shrink-0 place-items-center overflow-hidden rounded-md bg-muted")}>
      {src ? <FallbackImage src={resolvePublicBackendUrl(src)} alt="" loading="lazy" className="size-full object-cover" fallback={icon} /> : icon}
      {more > 0 && (
        <span className="absolute bottom-1 right-1 rounded-sm bg-background px-1.5 text-sm font-semibold text-foreground">
          +{more}<span className="sr-only"> more {more === 1 ? "item" : "items"}</span>
        </span>
      )}
    </span>
  );
}
