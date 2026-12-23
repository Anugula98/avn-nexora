import React from "react";
import { fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

// The lazy 3D components are replaced by their props; WebGL cannot run in jsdom.
vi.mock("next/dynamic", () => ({
  default: () =>
    function Lazy3D(props: Record<string, unknown>) {
      return <div data-testid="viewer">{JSON.stringify(props)}</div>;
    },
}));
vi.mock("@/components/three/Turntable", () => ({
  Turntable: ({ model, colour }: Record<string, unknown>) => <div data-testid="viewer">{JSON.stringify({ model, colour })}</div>,
}));
vi.mock("next/navigation", () => ({ useRouter: () => ({ push: vi.fn() }) }));

import { ProductInteractive } from "@/components/catalog/ProductInteractive";
import type { Product, ProductVariant } from "@/services/catalog";
import { canRun3D } from "@/lib/webgl";

const variant = (id: number, title: string, colour_hex: string): ProductVariant => ({
  id, title, colour_hex, sku: `SKU-${id}`, price_inr: "100.00", gst_rate: "18.00", hsn_code: "3916",
  colour: "", material: "PLA", is_active: true, stock_status: "in_stock", low_stock_count: null,
});
const filament: Product = {
  id: 1, name: "PLA", slug: "pla", product_type: "filament", brand_name: "B", brand_slug: "b",
  category_name: "C", category_slug: "c", short_description: "", is_demo: true, is_bundle: false,
  bundle_discount_percent: "0.00",
  media: [{ id: 9, image_url: "/front.png", thumb_url: "", medium_url: "", alt_text: "Front", is_primary: true }],
  variants: [variant(1, "Matte Black", "#111111"), variant(2, "Silk Cyan", "#00e5ff"), variant(3, "Sample", "")],
};
const MODEL = "https://res.cloudinary.com/demo/raw/upload/printer.glb";
const tab = () => screen.queryByRole("button", { name: "View in 3D" });
const shown = () => JSON.parse(screen.getByTestId("viewer").textContent ?? "{}");

beforeEach(() => {
  window.history.replaceState(null, "", "/"); // choosing a variant writes its SKU here
  vi.stubGlobal("WebGLRenderingContext", function WebGLRenderingContext() {});
  vi.spyOn(HTMLCanvasElement.prototype, "getContext").mockReturnValue({} as RenderingContext);
});
afterEach(() => {
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

describe("product page 3D view", () => {
  it("opens on the image, then shows the chosen colour in 3D", () => {
    render(<ProductInteractive product={filament} />);
    expect(screen.queryByTestId("viewer")).not.toBeInTheDocument();
    fireEvent.click(tab()!);
    expect(shown()).toEqual({ model: "spool", colour: "#111111" });
    fireEvent.click(screen.getByRole("button", { name: "Silk Cyan" }));
    expect(shown()).toEqual({ model: "spool", colour: "#00e5ff" });
    fireEvent.click(tab()!);
    expect(screen.queryByTestId("viewer")).not.toBeInTheDocument();
    expect(screen.getByLabelText("Enlarge product image")).toBeInTheDocument();
  });

  it("offers the model of any product that has one", () => {
    render(<ProductInteractive product={{ ...filament, product_type: "printer", model_3d_url: MODEL }} />);
    fireEvent.click(tab()!);
    expect(shown()).toEqual({ url: MODEL, name: "PLA" });
  });

  it("shows no 3D control without a model or without WebGL", () => {
    const { unmount } = render(<ProductInteractive product={{ ...filament, product_type: "printer" }} />);
    expect(tab()).not.toBeInTheDocument();
    unmount();
    vi.spyOn(HTMLCanvasElement.prototype, "getContext").mockReturnValue(null);
    render(<ProductInteractive product={filament} />);
    expect(tab()).not.toBeInTheDocument();
  });

  it("shows the chosen variant's own photo until another picture is picked", () => {
    const media = [
      ...filament.media, { ...filament.media[0], id: 10, variant_id: 2, image_url: "/cyan.png", alt_text: "Cyan spool", is_primary: false },
    ];
    render(<ProductInteractive product={{ ...filament, media }} />);
    const shownPhoto = () => screen.getByRole("button", { name: "Enlarge product image" }).querySelector("img");
    expect(shownPhoto()).toHaveAttribute("alt", "Front");
    fireEvent.click(screen.getByRole("button", { name: "Silk Cyan" }));
    expect(shownPhoto()).toHaveAttribute("alt", "Cyan spool");
    fireEvent.click(screen.getByRole("button", { name: "Front" }));
    expect(shownPhoto()).toHaveAttribute("alt", "Front");
  });

  it("uses the 3D view as the picture of a product without photos", () => {
    render(<ProductInteractive product={{ ...filament, product_type: "resin", media: [] }} />);
    expect(shown()).toEqual({ model: "resin", colour: "#111111" });
    expect(tab()).not.toBeInTheDocument();
  });

  it.each([
    ["ANGLE (Google, Vulkan 1.3.0 (SwiftShader Device (Subzero)), SwiftShader driver)", false],
    ["ANGLE (Intel, Intel(R) UHD Graphics Direct3D11 vs_5_0 ps_5_0, D3D11)", true],
  ])("runs 3D on %s: %s", (renderer, expected) => {
    vi.spyOn(HTMLCanvasElement.prototype, "getContext").mockReturnValue({
      getExtension: (name: string) => (name === "WEBGL_debug_renderer_info" ? { UNMASKED_RENDERER_WEBGL: 1 } : null),
      getParameter: () => renderer,
    } as unknown as RenderingContext);
    expect(canRun3D()).toBe(expected);
  });
});
