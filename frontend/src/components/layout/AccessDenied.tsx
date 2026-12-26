import React from "react";
import { SignInLink } from "@/components/account/SignInLink";
import { ApiError } from "@/services/api";

export type DeniedStatus = 401 | 403;

/** 401 or 403 when `err` is the backend refusing access, otherwise null. */
export function accessDeniedStatus(err: unknown): DeniedStatus | null {
  if (err instanceof ApiError && (err.status === 401 || err.status === 403)) return err.status;
  return null;
}

/**
 * Shown instead of a staff page when the backend refuses access. The backend's RBAC is the
 * source of truth, so a page only renders its controls after its first request succeeds.
 */
export function AccessDenied({
  title,
  status,
  message,
}: {
  title: string;
  status: DeniedStatus;
  message?: string;
}) {
  return (
    <div className="space-y-4 py-4">
      <h1 className="text-3xl font-bold">{title}</h1>
      <div
        role="alert"
        className="rounded-md border border-red-500/40 bg-red-500/10 p-3 text-sm text-red-700 dark:text-red-300"
      >
        {status === 401
          ? "Sign in with a staff account to open this page."
          : message || "You do not have permission to open this page."}
      </div>
      {status === 401 && (
        <SignInLink className="inline-flex text-sm font-semibold text-primary underline">
          Sign in
        </SignInLink>
      )}
    </div>
  );
}
