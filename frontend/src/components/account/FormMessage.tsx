import type { ReactNode } from "react";
import { Alert } from "@/components/ui/alert";

/** What is wrong with the whole form. It takes the keyboard focus: see useFormErrors. */
export function FormMessage({ children }: { children: ReactNode }) {
  return children ? <div data-form-message tabIndex={-1} className="rounded-md outline-offset-2"><Alert>{children}</Alert></div> : null;
}
