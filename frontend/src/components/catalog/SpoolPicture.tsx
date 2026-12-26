import type { CSSProperties } from "react";
import { cn } from "@/lib/utils";

/** How many spools a picture shows. Other pack sizes use the nearest smaller one. */
export type PackSize = 1 | 5 | 10;

export const packSize = (spools: number): PackSize => (spools >= 10 ? 10 : spools >= 5 ? 5 : 1);

/**
 * A rendered spool, or a stack of them, in any filament colour: the colour lies under the picture
 * and shows through where the filament is. Styles: "Spool pictures" in globals.css.
 */
export function SpoolPicture({ colour, spools = 1, className }: { colour: string; spools?: number; className?: string }) {
  return (
    <span
      aria-hidden="true" className={cn("spool-picture", className)} data-spools={packSize(spools)}
      style={{ "--filament": colour } as CSSProperties}
    />
  );
}
