import type { Metadata } from "next";
import { PrintConfigurator } from "@/components/printing/PrintConfigurator";

export const metadata: Metadata = {
  title: "Custom 3D Printing | AVN Nexora",
  description:
    "Upload your STL, 3MF, OBJ, or STEP 3D model, preview dimensions in 3D, and configure material, colour, layer height, infill, and finishing.",
};

export default function CustomPrintPage() {
  return (
    <main className="mx-auto max-w-6xl px-4 py-8 sm:py-10">
      <div className="mb-6">
        <h1 className="text-2xl sm:text-3xl font-bold tracking-tight text-foreground">
          Custom 3D Printing
        </h1>
        <p className="mt-1 text-sm text-muted-foreground">
          Upload a 3D model to inspect dimensions, check printer fit, and configure print options.
        </p>
      </div>
      <PrintConfigurator />
    </main>
  );
}
