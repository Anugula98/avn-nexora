"use client";

import { useEffect } from "react";
import "./globals.css";
import { buttonVariants } from "@/components/ui/button";
import { ErrorState } from "@/components/ui/states";
import { reportError } from "@/lib/reportError";

/** The last resort: the layout itself broke, so this page brings its own document, styles and theme. */
export default function GlobalError({ error, retry }: { error: unknown; retry: () => void }) {
  useEffect(() => {
    console.error(error);
    reportError(error);
    if (window.localStorage.getItem("avn-theme") === "light") document.documentElement.classList.remove("dark");
  }, [error]);
  return (
    <html lang="en" className="dark" suppressHydrationWarning>
      <body className="min-h-screen bg-background text-foreground antialiased">
        <title>Something went wrong | AVN Nexora</title>
        <main className="mx-auto max-w-2xl px-4 py-16">
          <ErrorState
            heading="h1" title="Something went wrong"
            text="The shop could not be shown. Please try again in a moment." onRetry={retry}
          >
            {/* A full page load: the app that a Link needs is what broke. */}
            {/* eslint-disable-next-line @next/next/no-html-link-for-pages */}
            <a href="/" className={buttonVariants({ variant: "outline" })}>Go to the homepage</a>
          </ErrorState>
        </main>
      </body>
    </html>
  );
}
