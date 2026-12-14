import React from "react";
import { fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
// Loaded up front: the first import of three.js is slow and would count against a test's time limit.
import "@/components/printing/ModelViewer3D";
import { PrintConfigurator } from "@/components/printing/PrintConfigurator";
import type { ModelFileDto, PrintOptionsResponse } from "@/services/printing";
import { mockApi, type MockRoute } from "@/test/mockApi";

const options: PrintOptionsResponse = {
  materials: [{ id: 1, name: "PLA", code: "pla", description: "", supports_allowed: true }],
  colors: [{ id: 10, name: "Graphite Black", hex_code: "#111827", material_ids: [1] }],
  layer_heights: [{ id: 20, label: "0.20 mm", height_mm: "0.200", material_ids: [1] }],
  infill_options: [{ id: 30, label: "20%", percentage: 20, material_ids: [1] }],
  finish_options: [{ id: 40, name: "As Printed", description: "", material_ids: [1] }],
  delivery_options: [{ id: 50, name: "Standard", code: "standard", estimated_days_label: "5-7 days" }],
  printers: [{ id: 1, name: "H2D", build_volume_x_mm: 350, build_volume_y_mm: 320, build_volume_z_mm: 325 }],
};

function modelFile(overrides: Partial<ModelFileDto> = {}): ModelFileDto {
  return {
    id: "f-1",
    original_name: "bracket.stl",
    size_bytes: 2048,
    format: "stl",
    declared_mime_type: "model/stl",
    status: "uploaded",
    rejection_reason: "",
    manual_review_required: false,
    analysis_status: "ok",
    analysis_result: { bounding_box_mm: { x: 100, y: 50, z: 20 }, fits_any_printer: true },
    analysis_error: "",
    analyzed_at: "2026-12-10T10:00:00Z",
    checksum_sha256: "abc",
    expires_at: null,
    uploaded_at: "2026-12-10T10:00:00Z",
    created_at: "2026-12-10T10:00:00Z",
    ...overrides,
  };
}

const base: MockRoute[] = [{ path: "/printing/options/", body: options }];
const init: MockRoute = {
  method: "POST", path: "/printing/uploads/init/", status: 201,
  body: {
    file: modelFile({ status: "pending_upload" }), upload_url: "/api/v1/printing/uploads/f-1/",
    upload_method: "PUT", expires_in: 600,
  },
};
const put: MockRoute = { method: "PUT", path: "/printing/uploads/f-1/", status: 204 };

async function chooseFile(name = "bracket.stl") {
  render(<PrintConfigurator />);
  await screen.findByLabelText("Material");
  const input = document.querySelector('input[type="file"]') as HTMLInputElement;
  fireEvent.change(input, { target: { files: [new File(["solid x"], name, { type: "model/stl" })] } });
}

afterEach(() => vi.unstubAllGlobals());

describe("custom print upload errors", () => {
  it("shows the backend reason when the upload is refused", async () => {
    mockApi([...base, {
      method: "POST", path: "/printing/uploads/init/", status: 400,
      body: { original_name: ["Unsupported file type. Upload STL, 3MF, OBJ or STEP."] },
    }]);
    await chooseFile("notes.txt");
    expect(await screen.findByRole("alert")).toHaveTextContent("Unsupported file type");
    expect(screen.getByText("Choose 3D File")).toBeInTheDocument();
  });

  it("reports a failed transfer to storage", async () => {
    mockApi([...base, init, { method: "PUT", path: "/printing/uploads/f-1/", status: 413 }]);
    await chooseFile();
    expect(await screen.findByRole("alert")).toHaveTextContent("Upload failed with status 413");
  });

  it("shows the storage refusal reason instead of a bare status", async () => {
    mockApi([...base, init, {
      method: "PUT", path: "/printing/uploads/f-1/", status: 403,
      body: { detail: "Signed upload URL has expired." },
    }]);
    await chooseFile();
    expect(await screen.findByRole("alert")).toHaveTextContent("Signed upload URL has expired.");
  });

  it("shows the analysis rejection when completing the upload fails", async () => {
    mockApi([...base, init, put, {
      method: "POST", path: "/printing/files/f-1/complete/", status: 422,
      body: { detail: "Model is not watertight and could not be repaired." },
    }]);
    await chooseFile();
    expect(await screen.findByRole("alert")).toHaveTextContent("not watertight");
  });

  it("explains a network failure instead of showing a raw browser error", async () => {
    mockApi([...base, { method: "POST", path: "/printing/uploads/init/", networkError: true }]);
    await chooseFile();
    const alert = await screen.findByRole("alert");
    expect(alert).not.toHaveTextContent("Failed to fetch");
    expect(alert).toHaveTextContent(/connection/i);
  });

  it("falls back to dimensions when WebGL is unavailable", { timeout: 30_000 }, async () => {
    mockApi([...base, init, put,
      { method: "POST", path: "/printing/files/f-1/complete/", body: modelFile() },
      { path: "/printing/files/f-1/download-url/", body: { download_url: "/api/v1/printing/files/f-1/raw/", expires_in: 300 } },
    ]);
    await chooseFile();
    // The viewer is code-split (three.js); importing it under jsdom can take several seconds.
    expect(
      await screen.findByText(/3D preview unavailable \(WebGL is disabled/, {}, { timeout: 25_000 })
    ).toBeInTheDocument();
    expect(screen.getByText(/Scaled dimensions: 100 × 50 × 20 mm/)).toBeInTheDocument();
  });
});
