import React from "react";
import { act, fireEvent, render, screen } from "@testing-library/react";
import type { BufferGeometry } from "three/src/Three.js";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

interface CanvasProps {
  active: boolean;
  onReady: () => void;
  onFail: () => void;
}
const { canvas } = vi.hoisted(() => ({ canvas: { props: null as null | CanvasProps } }));
vi.mock("next/dynamic", () => ({
  default: () =>
    function MockCanvas(props: CanvasProps) {
      canvas.props = props;
      return <div data-testid="canvas" />;
    },
}));

import { Hero3D } from "@/components/storefront/Hero3D";
import { BUILD_SECONDS, FADE_SECONDS, HOLD_SECONDS, heroTimeline } from "@/lib/three/heroTimeline";
import { createBlades, createHub } from "@/lib/three/impeller";

let intersect: (visible: boolean) => void;
const media = { reduce: false, coarse: false };

beforeEach(() => {
  media.reduce = false;
  media.coarse = false;
  canvas.props = null;
  vi.stubGlobal(
    "IntersectionObserver",
    class {
      constructor(callback: (entries: { isIntersecting: boolean }[]) => void) {
        intersect = (visible) => callback([{ isIntersecting: visible }]);
      }
      observe() {}
      disconnect() {}
    }
  );
  vi.stubGlobal("requestIdleCallback", (run: () => void) => {
    run();
    return 1;
  });
  vi.stubGlobal("cancelIdleCallback", () => {});
  vi.stubGlobal("matchMedia", (query: string) => ({
    matches: query.includes("reduced-motion") ? media.reduce : media.coarse,
  }));
  vi.stubGlobal("WebGLRenderingContext", function WebGLRenderingContext() {});
  vi.spyOn(HTMLCanvasElement.prototype, "getContext").mockReturnValue({} as RenderingContext);
});
afterEach(() => {
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

const hero = () =>
  render(
    <Hero3D>
      <span role="img" aria-label="Poster" />
    </Hero3D>
  );

describe("3D hero", () => {
  it("loads only when visible, keeps the poster, and can be paused", () => {
    hero();
    expect(screen.queryByTestId("canvas")).not.toBeInTheDocument();
    act(() => intersect(true));
    expect(screen.getByTestId("canvas")).toBeInTheDocument();
    expect(canvas.props?.active).toBe(true);
    act(() => canvas.props?.onReady());
    fireEvent.click(screen.getByRole("button", { name: "Pause animation" }));
    expect(canvas.props?.active).toBe(false);
    fireEvent.click(screen.getByRole("button", { name: "Play animation" }));
    expect(canvas.props?.active).toBe(true);
    act(() => intersect(false));
    expect(canvas.props?.active).toBe(false);
    expect(screen.getByRole("img", { name: "Poster" })).toBeInTheDocument();
  });

  it("returns to the poster when the scene fails", () => {
    hero();
    act(() => intersect(true));
    act(() => canvas.props?.onFail());
    expect(screen.queryByTestId("canvas")).not.toBeInTheDocument();
    expect(screen.getByRole("img", { name: "Poster" })).toBeInTheDocument();
  });

  it.each<[string, () => void]>([
    ["reduced motion", () => { media.reduce = true; }],
    ["data saver", () => {
      vi.stubGlobal("navigator", { hardwareConcurrency: 8, connection: { saveData: true } });
    }],
    ["a low-power phone", () => {
      media.coarse = true;
      vi.stubGlobal("navigator", { hardwareConcurrency: 4 });
    }],
    ["no WebGL", () => {
      vi.spyOn(HTMLCanvasElement.prototype, "getContext").mockReturnValue(null);
    }],
  ])("stays on the poster with %s", (_label, arrange) => {
    hero();
    arrange();
    act(() => intersect(true));
    expect(screen.queryByTestId("canvas")).not.toBeInTheDocument();
    expect(screen.getByRole("img", { name: "Poster" })).toBeInTheDocument();
  });
});

describe("hero build loop", () => {
  it("builds, holds, fades and restarts", () => {
    expect(heroTimeline(0)).toEqual({ progress: 0, opacity: 1, printing: true });
    expect(heroTimeline(BUILD_SECONDS / 2).progress).toBe(0.5);
    expect(heroTimeline(BUILD_SECONDS + 1)).toEqual({ progress: 1, opacity: 1, printing: false });
    expect(heroTimeline(BUILD_SECONDS + HOLD_SECONDS + FADE_SECONDS / 2).opacity).toBeCloseTo(0.5);
    expect(heroTimeline(BUILD_SECONDS + HOLD_SECONDS + FADE_SECONDS)).toEqual(heroTimeline(0));
  });

  // The cut surface is drawn from back faces, so every face must point outwards.
  it.each<[string, BufferGeometry]>([
    ["hub", createHub()],
    ["blades", createBlades()],
  ])("builds the %s with outward faces", (_name, geometry) => {
    const { position } = geometry.attributes;
    const index = geometry.index!;
    const at = (i: number) => {
      const vertex = index.getX(i);
      return [position.getX(vertex), position.getY(vertex), position.getZ(vertex)];
    };
    let volume = 0;
    for (let i = 0; i < index.count; i += 3) {
      const [a, b, c] = [at(i), at(i + 1), at(i + 2)];
      volume +=
        (a[0] * (b[1] * c[2] - b[2] * c[1]) +
          a[1] * (b[2] * c[0] - b[0] * c[2]) +
          a[2] * (b[0] * c[1] - b[1] * c[0])) / 6;
    }
    expect(volume).toBeGreaterThan(0.1);
  });
});
