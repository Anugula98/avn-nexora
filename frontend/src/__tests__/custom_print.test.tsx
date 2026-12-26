import React from "react";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import {
  checkFitsAnyPrinter,
  computeScaledDimensions,
  type PrintOptionsResponse,
} from "@/services/printing";
import { PrintConfigurator } from "@/components/printing/PrintConfigurator";

const mockOptions: PrintOptionsResponse = {
  materials: [
    { id: 1, name: "PLA", code: "pla", description: "Rigid", supports_allowed: true },
    { id: 2, name: "Resin", code: "resin", description: "SLA", supports_allowed: true },
  ],
  colors: [
    { id: 10, name: "Graphite Black", hex_code: "#111827", material_ids: [1, 2] },
    { id: 11, name: "Electric Cyan", hex_code: "#06B6D4", material_ids: [1] },
    { id: 12, name: "Translucent Grey", hex_code: "#94A3B8", material_ids: [2] },
  ],
  layer_heights: [
    { id: 20, label: "0.20 mm", height_mm: "0.200", material_ids: [1] },
    { id: 21, label: "0.05 mm", height_mm: "0.050", material_ids: [2] },
  ],
  infill_options: [
    { id: 30, label: "20%", percentage: 20, material_ids: [1] },
    { id: 31, label: "100%", percentage: 100, material_ids: [1, 2] },
  ],
  finish_options: [{ id: 40, name: "As Printed", description: "", material_ids: [1, 2] }],
  delivery_options: [
    { id: 50, name: "Standard Delivery", code: "standard", estimated_days_label: "5-7 days" },
  ],
  printers: [
    {
      id: 1,
      name: "Bambu Lab H2D",
      build_volume_x_mm: 350,
      build_volume_y_mm: 320,
      build_volume_z_mm: 325,
    },
  ],
};

vi.mock("@/services/printing", async (importOriginal) => {
  const actual = await importOriginal<typeof import("@/services/printing")>();
  return {
    ...actual,
    getPrintOptions: vi.fn(async () => mockOptions),
  };
});

describe("Phase 3C Custom Printing Helpers & Configurator", () => {
  it("computes scaled dimensions and checks printer build volume", () => {
    const dims = computeScaledDimensions({ x: 100, y: 100, z: 100 }, 200);
    expect(dims).toEqual({ x: 200, y: 200, z: 200 });
    expect(checkFitsAnyPrinter(dims, mockOptions.printers)).toBe(true);

    const oversized = computeScaledDimensions({ x: 100, y: 100, z: 100 }, 400);
    expect(checkFitsAnyPrinter(oversized, mockOptions.printers)).toBe(false);
  });

  it("filters compatible options when material changes and renders WebGL-safe UI", async () => {
    render(<PrintConfigurator />);

    await waitFor(() => {
      expect(screen.getByLabelText("Material")).toBeInTheDocument();
    });

    // Initially PLA is selected -> Electric Cyan is visible, Translucent Grey is hidden
    expect(screen.getByRole("button", { name: "Electric Cyan" })).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Translucent Grey" })).not.toBeInTheDocument();

    // Switch material to Resin -> Translucent Grey appears, Electric Cyan hides
    fireEvent.click(screen.getByRole("button", { name: "Resin" }));
    expect(screen.getByRole("button", { name: "Translucent Grey" })).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Electric Cyan" })).not.toBeInTheDocument();
  });
});
