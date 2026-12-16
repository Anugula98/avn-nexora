import type { Metadata } from "next";
import { PageHeader } from "@/components/ui/page-header";
import { PrintConfigurator } from "@/components/printing/PrintConfigurator";

export const metadata: Metadata = {
  title: "Custom 3D Printing | AVN Nexora",
  description:
    "Upload your STL, 3MF, OBJ, or STEP 3D model, preview dimensions in 3D, and configure material, colour, layer height, infill, and finishing.",
};

export default function CustomPrintPage() {
  return (
    <div className="space-y-8 py-4">
      <PageHeader
        title="Custom 3D Printing"
        text="Upload a 3D model, check its size, choose how it is printed and ask for a price."
      />
      <PrintConfigurator />
    </div>
  );
}
