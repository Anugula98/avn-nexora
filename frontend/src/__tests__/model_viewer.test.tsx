import React from "react";
import { fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { mockApi } from "@/test/mockApi";

// A real WebGL canvas cannot run in jsdom; the scene itself is not under test here.
vi.mock("@react-three/fiber", () => ({ Canvas: () => <div data-testid="canvas" /> }));
vi.mock("@react-three/drei", () => ({ Grid: () => null, OrbitControls: () => null }));

import { ModelViewer3D } from "@/components/printing/ModelViewer3D";

const SIGNED = "https://files.example.invalid/model.stl";

beforeEach(() => {
  vi.stubGlobal("WebGLRenderingContext", function WebGLRenderingContext() {});
  vi.spyOn(HTMLCanvasElement.prototype, "getContext").mockReturnValue({} as RenderingContext);
});
afterEach(() => {
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

function viewer(props: Partial<React.ComponentProps<typeof ModelViewer3D>> = {}) {
  return (
    <ModelViewer3D
      signedUrl={SIGNED}
      format="stl"
      scalePercent={100}
      colorHex="#06B6D4"
      dimensionsMm={{ x: 100, y: 50, z: 20 }}
      fitsAnyPrinter
      {...props}
    />
  );
}

describe("3D viewer when the model cannot be loaded", () => {
  it("says so when the file request fails, instead of an empty scene", async () => {
    mockApi([{ path: /model\.stl/, status: 404, body: null }]);
    render(viewer());
    expect(await screen.findByRole("alert")).toHaveTextContent(/3D preview could not be loaded/);
    expect(screen.getByText(/100 × 50 × 20 mm/)).toBeInTheDocument();
  });

  it("says so when the file is not a readable model", async () => {
    vi.stubGlobal("fetch", vi.fn(async () => new Response(new Uint8Array([1, 2, 3]), { status: 200 })));
    render(viewer());
    expect(await screen.findByRole("alert")).toHaveTextContent(/3D preview could not be loaded/);
  });
});

describe("3D viewer controls", () => {
  const printer = { id: 1, name: "Small One", build_volume_x_mm: 60, build_volume_y_mm: 110, build_volume_z_mm: 60 };

  beforeEach(() => mockApi([{ path: /model\.stl/, status: 404, body: null }]));

  it("names the chosen printer when only a larger one fits, and allows a 90 degree turn", () => {
    const { rerender } = render(viewer({ printer }));
    expect(screen.queryByText(/Too big/)).not.toBeInTheDocument(); // 100 x 50 fits turned on 60 x 110
    rerender(viewer({ printer, dimensionsMm: { x: 200, y: 100, z: 40 } }));
    expect(screen.getByText(/200 × 100 × 40 mm/)).toBeInTheDocument();
    expect(screen.getByText(/Too big for Small One/)).toBeInTheDocument();
    rerender(viewer({ printer, dimensionsMm: { x: 900, y: 900, z: 900 }, fitsAnyPrinter: false }));
    expect(screen.getByText(/Too big for our printers/)).toBeInTheDocument();
  });

  it("switches the display mode and explains the overhang colours", () => {
    render(viewer());
    fireEvent.click(screen.getByRole("button", { name: "Overhangs" }));
    expect(screen.getByRole("button", { name: "Overhangs" })).toHaveAttribute("aria-pressed", "true");
    expect(screen.getByText(/usually need supports/)).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Wireframe" }));
    expect(screen.queryByText(/usually need supports/)).not.toBeInTheDocument();
  });
});
