import { useEffect, useRef, useState } from "react";
import { ApiError } from "@/services/api";

export type FieldErrors = Partial<Record<string, string>>;

export const checks = {
  name: (value: string) => (value.trim() ? "" : "Enter your name."),
  email: (value: string) => (!value.trim() ? "Enter your email."
    : /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(value.trim()) ? "" : "This email looks incomplete."),
  phone: (value: string) => (!value.trim() ? "Enter your phone number."
    : /^(\+?91)?[6-9]\d{9}$/.test(value.replace(/[\s-]/g, "")) ? "" : "Enter a 10-digit Indian mobile number."),
  newPassword: (value: string) => {
    const missing = 10 - value.length;
    if (!value) return "Choose a password with at least 10 characters.";
    return missing > 0 ? `Add ${missing} more character${missing === 1 ? "" : "s"}.` : "";
  },
  code: (value: string) => (/^\d{6}$/.test(value.replace(/\s/g, "")) ? "" : "Enter all 6 digits."),
};

/** What to tell the customer when the shop refused the form or could not be reached. */
export function authMessage(error: unknown, otherwise: string): string {
  if (!(error instanceof ApiError)) return otherwise;
  if (error.status === 429) return "Too many attempts. Wait a few minutes, then try again.";
  return error.message || otherwise;
}

/** The reasons that belong to one box each, by the names of the API. */
export function fieldErrors(error: unknown, names: Record<string, string>): FieldErrors {
  const details = error instanceof ApiError && error.status === 400 ? error.details : null;
  const found: FieldErrors = {};
  for (const [name, box] of Object.entries(names)) {
    const reasons = details?.[name];
    if (Array.isArray(reasons) && reasons.length) found[box] = reasons.join(" ");
  }
  return found;
}

/** Errors of a form. After each new set the keyboard goes to the first box that is wrong, or to the message. */
export function useFormErrors() {
  const form = useRef<HTMLFormElement>(null);
  const [state, setState] = useState<{ fields: FieldErrors; message: string }>({ fields: {}, message: "" });
  useEffect(() => {
    if (!state.message && !Object.values(state.fields).some(Boolean)) return;
    form.current?.querySelector<HTMLElement>('[aria-invalid="true"], [data-form-message]')?.focus();
  }, [state]);
  return { form, ...state, setErrors: (fields: FieldErrors, message = "") => setState({ fields, message }) };
}
