import { cn } from "@/lib/utils";

/** A row of buttons of which one is on, such as Solid / Overhangs / Wireframe. */
export const segments = "inline-flex flex-wrap rounded-md border border-border bg-surface p-0.5 text-sm";

export function segment(on: boolean) {
  return cn("min-h-11 rounded-md px-3 font-semibold", on ? "bg-primary text-primary-foreground" : "text-muted-foreground hover:text-foreground");
}
