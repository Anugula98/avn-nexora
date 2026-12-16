import type { ReactNode } from "react";
import { cn } from "@/lib/utils";
import { icons } from "./icons";

const tones = {
  info: { icon: icons.info, box: "border-primary/40 bg-primary/10", mark: "text-primary" },
  success: { icon: icons.done, box: "border-success/40 bg-success/10", mark: "text-success" },
  warning: { icon: icons.warning, box: "border-warning/40 bg-warning/10", mark: "text-warning" },
  danger: { icon: icons.warning, box: "border-danger/40 bg-danger/10", mark: "text-danger" },
};

/** A message on the page. Screen readers announce it: a danger message at once, the others politely. */
export function Alert({ tone = "danger", className, children }: {
  tone?: keyof typeof tones;
  className?: string;
  children: ReactNode;
}) {
  const { icon: Icon, box, mark } = tones[tone];
  return (
    <div role={tone === "danger" ? "alert" : "status"} className={cn("flex items-start gap-3 rounded-md border p-3 text-sm text-foreground", box, className)}>
      <Icon size={20} className={cn("shrink-0", mark)} aria-hidden="true" />
      <div className="min-w-0 flex-1 break-words [&_a]:font-semibold [&_a]:text-foreground [&_a]:underline">{children}</div>
    </div>
  );
}
