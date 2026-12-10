import React from "react";
import { render, screen } from "@testing-library/react";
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

function viewer() {
  return (
    <ModelViewer3D
      signedUrl={SIGNED}
      format="stl"
      scalePercent={100}
      colorHex="#06B6D4"
      dimensionsMm={{ x: 100, y: 50, z: 20 }}
      fitsAnyPrinter
    />
  );
}

describe("3D viewer when the model cannot be loaded", () => {
  it("says so when the file request fails, instead of an empty scene", async () => {
    mockApi([{ path: /model\.stl/, status: 404, body: null }]);
    render(viewer());
    expect(await screen.findByRole("alert")).toHaveTextContent(/could not load the 3D preview/i);
    expect(screen.getByText(/100 × 50 × 20 mm/)).toBeInTheDocument();
  });

  it("says so when the file is not a readable model", async () => {
    vi.stubGlobal("fetch", vi.fn(async () => new Response(new Uint8Array([1, 2, 3]), { status: 200 })));
    render(viewer());
    expect(await screen.findByRole("alert")).toHaveTextContent(/could not load the 3D preview/i);
  });
});
