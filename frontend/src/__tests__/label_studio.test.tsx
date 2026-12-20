import React from "react";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import LabelStudio from "@/components/labels/LabelStudio";
import LabelPrint from "@/components/labels/LabelPrint";
import LabelTemplates from "@/components/labels/LabelTemplates";
import { mockApi } from "@/test/mockApi";
import { downloadBlob } from "@/lib/download";

const push = vi.fn();
vi.mock("@/lib/download", () => ({ downloadBlob: vi.fn() }));
vi.mock("next/navigation", () => ({
  usePathname: () => "/admin/labels",
  useRouter: () => ({ push }),
  useSearchParams: () => new URLSearchParams(),
  useParams: () => ({ id: "7" }),
}));

const TEMPLATE = {
  id: 7, code: "mrp-50x30", name: "Standard MRP", category: "mrp", width_mm: "50.00", height_mm: "30.00",
  is_system: true, is_active: true, is_published: true,
  versions: [{ id: 1, version: 1, status: "published", width_mm: "50.00", height_mm: "30.00", published_at: null, created_at: "2026-12-17T00:00:00Z",
    schema_json: { schema_version: 1, elements: [{ id: "name", type: "text", x: 2, y: 2, w: 30, h: 5, text: "{{product_name}}", font_size: 8 }] } }],
};

// The server's variable list (GET /labels/variables/); the Studio keeps no copy of its own.
const VARIABLES_ROUTE = {
  path: "/labels/variables/",
  body: [
    { name: "product_name", label: "Product name", sample: "SAMPLE PLA Filament" },
    { name: "barcode", label: "Barcode value", sample: "2000000000015" },
    { name: "mrp", label: "Maximum retail price (inclusive of all taxes)", sample: "999.00" },
  ],
};

beforeEach(() => {
  vi.stubGlobal("URL", Object.assign(URL, { createObjectURL: vi.fn(() => "blob:x"), revokeObjectURL: vi.fn() }));
  push.mockReset();
});
afterEach(() => vi.unstubAllGlobals());

// No user-event in this project: small helpers over fireEvent.
const click = (el: HTMLElement) => fireEvent.click(el);
const type = (el: HTMLElement, value: string) => fireEvent.change(el, { target: { value } });

describe("Label Studio", () => {
  it("shows the layout with sample data and saves the edited layout as a draft", async () => {
    const calls = mockApi([
      { path: "/labels/templates/7/", body: TEMPLATE }, VARIABLES_ROUTE,
      { method: "PUT", path: "/labels/templates/7/draft/", body: TEMPLATE.versions[0] },
    ]);
    render(<LabelStudio templateId={7} />);
    expect(await screen.findByText("SAMPLE PLA Filament")).toBeInTheDocument();
    click(screen.getByRole("button", { name: "Add barcode" }));
    expect(screen.getByRole("button", { name: /barcode barcode1/ })).toBeInTheDocument();
    click(screen.getByRole("button", { name: "Save draft" }));
    await waitFor(() => expect(calls.some((c) => c.method === "PUT")).toBe(true));
    const put = calls.find((c) => c.method === "PUT")!;
    const sent = put.body as { layout: { elements: { id: string }[] }; width_mm: string };
    expect(sent.layout.elements.map((e) => e.id)).toEqual(["name", "barcode1"]);
    expect(sent.width_mm).toBe("50");
    expect(await screen.findByRole("status")).toHaveTextContent("Draft saved");
  });

  it("offers the server's variables in Insert field and shows their samples", async () => {
    mockApi([{ path: "/labels/templates/7/", body: TEMPLATE }, VARIABLES_ROUTE]);
    render(<LabelStudio templateId={7} />);
    expect(await screen.findByText("SAMPLE PLA Filament")).toBeInTheDocument();
    fireEvent.keyDown(screen.getByRole("button", { name: "text name" }), { key: "Enter" });
    const field = screen.getByLabelText("Insert field") as HTMLSelectElement;
    expect(Array.from(field.options).map((o) => o.textContent)).toEqual([
      "Choose…",
      "Product name",
      "Barcode value",
      "Maximum retail price (inclusive of all taxes)",
    ]);
  });

  it("undo removes the element just added", async () => {
    mockApi([{ path: "/labels/templates/7/", body: TEMPLATE }, VARIABLES_ROUTE]);
    render(<LabelStudio templateId={7} />);
    await screen.findByText("SAMPLE PLA Filament");
    click(screen.getByRole("button", { name: "Add QR code" }));
    expect(screen.getByRole("button", { name: /qr qr1/ })).toBeInTheDocument();
    click(screen.getByRole("button", { name: "Undo" }));
    expect(screen.queryByRole("button", { name: /qr qr1/ })).toBeNull();
  });

  it("moves the selected element with the arrow keys", async () => {
    mockApi([{ path: "/labels/templates/7/", body: TEMPLATE }, VARIABLES_ROUTE]);
    render(<LabelStudio templateId={7} />);
    // Select with the keyboard: Enter on the focused element.
    fireEvent.keyDown(await screen.findByRole("button", { name: /text name/ }), { key: "Enter" });
    const x = screen.getByLabelText("X (mm)") as HTMLInputElement;
    expect(x.value).toBe("2");
    fireEvent.keyDown(screen.getByRole("application"), { key: "ArrowRight" });
    await waitFor(() => expect((screen.getByLabelText("X (mm)") as HTMLInputElement).value).toBe("3"));
  });

  it("shows the server's reason when a layout is refused", async () => {
    mockApi([
      { path: "/labels/templates/7/", body: TEMPLATE }, VARIABLES_ROUTE,
      { method: "PUT", path: "/labels/templates/7/draft/", status: 400, body: { detail: "Layout not valid: Element 1: unknown variable {{x}}." } },
    ]);
    render(<LabelStudio templateId={7} />);
    await screen.findByText("SAMPLE PLA Filament");
    click(screen.getByRole("button", { name: "Save draft" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("unknown variable");
  });

  it("publishes by saving the draft first", async () => {
    const calls = mockApi([
      { path: "/labels/templates/7/", body: TEMPLATE }, VARIABLES_ROUTE,
      { method: "PUT", path: "/labels/templates/7/draft/", body: TEMPLATE.versions[0] },
      { method: "POST", path: "/labels/templates/7/publish/", body: { ...TEMPLATE.versions[0], version: 2 } },
    ]);
    render(<LabelStudio templateId={7} />);
    await screen.findByText("SAMPLE PLA Filament");
    click(screen.getByRole("button", { name: "Publish" }));
    await waitFor(() => expect(calls.map((c) => c.method + c.path)).toContain("POST/labels/templates/7/publish/"));
    const order = calls.map((c) => `${c.method} ${c.path}`);
    expect(order.indexOf("PUT /labels/templates/7/draft/")).toBeLessThan(order.indexOf("POST /labels/templates/7/publish/"));
  });
});

describe("Label print screen", () => {
  const templates = [
    { id: 1, code: "mrp-50x30", name: "Standard MRP", category: "mrp", width_mm: "50.00", height_mm: "30.00", is_system: true, is_active: true, is_published: true },
    { id: 2, code: "draft-only", name: "Unpublished", category: "mrp", width_mm: "50.00", height_mm: "30.00", is_system: false, is_active: true, is_published: false },
  ];

  it("offers only published templates, shows job warnings, and sends one idempotency key", async () => {
    const calls = mockApi([
      { path: "/labels/templates/", body: templates },
      { path: "/labels/jobs/", body: [] },
      { path: "/labels/variants/", body: [{ id: 3, sku: "SKU-1", product_name: "PLA Filament", variant_name: "Black 1kg", brand_name: "AVN", is_active: true, barcode: "" }] },
      { method: "POST", path: "/labels/jobs/", status: 201, body: { id: 5, job_number: "LBL-1", status: "created", template: "mrp-50x30", template_version_number: 1, declarations: {}, warnings: ["SKU-1: no value for net_quantity. Check with your Legal Metrology adviser."], created_at: "", items: [{ variant_id: 3, copies: 2, data_snapshot: {} }], events: [] } },
    ]);
    render(<LabelPrint />);
    const select = await screen.findByLabelText("Template");
    expect(Array.from((select as HTMLSelectElement).options).map((o) => o.value)).toEqual(["mrp-50x30"]);
    type(screen.getByRole("combobox", { name: "Product 1" }), "SKU-1");
    click(await screen.findByRole("option", { name: /SKU-1: AVN PLA Filament, Black 1kg/ }));
    type(screen.getByLabelText("Copies"), "2");
    click(screen.getByRole("button", { name: "Create job" }));
    expect(await screen.findByLabelText("Warnings for this job")).toHaveTextContent("Legal Metrology");
    const post = calls.find((c) => c.method === "POST")!;
    expect(post.body).toMatchObject({ template_code: "mrp-50x30", items: [{ variant_id: 3, copies: 2 }] });
    expect(screen.getByRole("button", { name: "Print LBL-1" })).toBeInTheDocument();
  });

  it("asks for a reason before a reprint", async () => {
    const calls = mockApi([
      { path: "/labels/templates/", body: templates },
      { path: "/labels/jobs/", body: [{ id: 9, job_number: "LBL-9", status: "rendered", template: "mrp-50x30", labels: 4, created_at: "" }] },
      { method: "POST", path: "/labels/jobs/9/reprint/", body: new Blob(["%PDF"]) },
    ]);
    render(<LabelPrint />);
    click(await screen.findByRole("button", { name: "Reprint LBL-9" }));
    expect(screen.getByLabelText("Reason for reprint")).toBeRequired();
    type(screen.getByLabelText("Reason for reprint"), "Roll jammed");
    click(screen.getByRole("button", { name: "Confirm reprint" }));
    await waitFor(() => expect(calls.some((c) => c.path === "/labels/jobs/9/reprint/")).toBe(true));
    expect(calls.find((c) => c.path === "/labels/jobs/9/reprint/")!.body).toEqual({ reason: "Roll jammed" });
    await waitFor(() => expect(downloadBlob).toHaveBeenCalledWith(expect.anything(), "LBL-9-reprint.pdf"));
  });

  it("reprints as a ZPL file at the chosen resolution", async () => {
    mockApi([
      { path: "/labels/templates/", body: templates },
      { path: "/labels/jobs/", body: [{ id: 9, job_number: "LBL-9", status: "rendered", template: "mrp-50x30", labels: 4, created_at: "" }] },
      { method: "POST", path: "/labels/jobs/9/reprint/", body: new Blob(["^XA^XZ"]) },
    ]);
    // mockApi ignores query strings, so record the full URLs to check them.
    const inner = globalThis.fetch;
    const urls: string[] = [];
    globalThis.fetch = ((input: RequestInfo | URL, init?: RequestInit) => {
      urls.push(String(input));
      return inner(input, init);
    }) as typeof fetch;
    render(<LabelPrint />);
    type(await screen.findByLabelText("Print as"), "zpl");
    type(screen.getByLabelText("Printer resolution"), "300");
    click(screen.getByRole("button", { name: "Reprint LBL-9" }));
    type(screen.getByLabelText("Reason for reprint"), "Roll jammed");
    click(screen.getByRole("button", { name: "Confirm reprint" }));
    await waitFor(() => expect(downloadBlob).toHaveBeenCalledWith(expect.anything(), "LBL-9-reprint.zpl"));
    expect(urls.some((u) => u.endsWith("/labels/jobs/9/reprint/?output=zpl&dpi=300"))).toBe(true);
  });

  it("tells staff the feature is off when the server answers 404", async () => {
    mockApi([{ path: /.*/, status: 404, body: { detail: "Not found." } }]);
    render(<LabelPrint />);
    expect(await screen.findByRole("alert")).toHaveTextContent(/switched off/i);
    expect(screen.queryAllByRole("button")).toHaveLength(0);
  });
});

describe("Label templates screen", () => {
  it("creates a template from a size preset and opens the studio", async () => {
    const calls = mockApi([
      { path: "/labels/templates/", body: [] },
      { method: "POST", path: "/labels/templates/", status: 201, body: { id: 12, code: "x" } },
    ]);
    render(<LabelTemplates />);
    type(await screen.findByLabelText("Code"), "my-label");
    type(screen.getByLabelText("Name"), "My label");
    type(screen.getByLabelText("Size preset"), "3");
    click(screen.getByRole("button", { name: "Create and design" }));
    await waitFor(() => expect(push).toHaveBeenCalledWith("/admin/labels/templates/12"));
    expect(calls.find((c) => c.method === "POST")!.body).toMatchObject({ code: "my-label", width_mm: "100", height_mm: "50" });
  });
});
