import React, { useState } from "react";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import VariantPicker from "@/components/labels/VariantPicker";
import LabelPrint from "@/components/labels/LabelPrint";
import { mockApi } from "@/test/mockApi";
import type { VariantChoice } from "@/services/labels";

vi.mock("@/lib/download", () => ({ downloadBlob: vi.fn() }));
vi.mock("next/navigation", () => ({
  usePathname: () => "/admin/labels",
  useRouter: () => ({ push: vi.fn() }),
  useSearchParams: () => new URLSearchParams(),
}));

const PLA: VariantChoice = { id: 3, sku: "PLA-BLK", product_name: "PLA Filament", variant_name: "Black 1kg", brand_name: "AVN", is_active: true, barcode: "2000000000015" };
const OLD: VariantChoice = { id: 4, sku: "PLA-OLD", product_name: "PLA Filament", variant_name: "Old stock", brand_name: "AVN", is_active: false, barcode: "" };

function Harness({ onPick }: { onPick: (v: VariantChoice | null) => void }) {
  const [value, setValue] = useState<VariantChoice | null>(null);
  return (
    <form>
      <VariantPicker id="vp" label="Product" value={value} onChange={(v) => { setValue(v); onPick(v); }} />
    </form>
  );
}

const combobox = () => screen.getByRole("combobox", { name: "Product" });

describe("VariantPicker", () => {
  it("searches as the person types and picks with the keyboard", async () => {
    const calls = mockApi([{ path: "/labels/variants/", body: [PLA, OLD] }]);
    const onPick = vi.fn();
    render(<Harness onPick={onPick} />);
    fireEvent.change(combobox(), { target: { value: "pla" } });
    const options = await screen.findAllByRole("option");
    expect(options.map((o) => o.textContent)).toEqual([
      "PLA-BLK: AVN PLA Filament, Black 1kg2000000000015",
      "PLA-OLD: AVN PLA Filament, Old stock (inactive)",
    ]);
    expect(combobox()).toHaveAttribute("aria-expanded", "true");
    expect(combobox()).toHaveAttribute("aria-activedescendant", options[0].id);
    fireEvent.keyDown(combobox(), { key: "ArrowDown" });
    expect(combobox()).toHaveAttribute("aria-activedescendant", options[1].id);
    expect(options[1]).toHaveAttribute("aria-selected", "true");
    fireEvent.keyDown(combobox(), { key: "Enter" });
    expect(onPick).toHaveBeenCalledWith(OLD);
    expect(screen.getByTestId("vp-chosen")).toHaveTextContent("PLA-OLD: AVN PLA Filament, Old stock (inactive)");
    expect(calls.filter((c) => c.path === "/labels/variants/")).toHaveLength(1);
  });

  it("says when nothing matches", async () => {
    mockApi([{ path: "/labels/variants/", body: [] }]);
    render(<Harness onPick={vi.fn()} />);
    fireEvent.change(combobox(), { target: { value: "zzz" } });
    expect(await screen.findByText("No product matches.")).toBeInTheDocument();
    expect(screen.queryByRole("listbox")).not.toBeInTheDocument();
  });

  it("reports a failed search", async () => {
    mockApi([{ path: "/labels/variants/", networkError: true }]);
    render(<Harness onPick={vi.fn()} />);
    fireEvent.change(combobox(), { target: { value: "pla" } });
    expect(await screen.findByText("Search failed. Try again.")).toBeInTheDocument();
  });

  it("Escape closes the list and Change clears the choice", async () => {
    mockApi([{ path: "/labels/variants/", body: [PLA] }]);
    const onPick = vi.fn();
    render(<Harness onPick={onPick} />);
    fireEvent.change(combobox(), { target: { value: "pla" } });
    await screen.findByRole("option");
    fireEvent.keyDown(combobox(), { key: "Escape" });
    expect(screen.queryByRole("listbox")).not.toBeInTheDocument();
    fireEvent.keyDown(combobox(), { key: "ArrowDown" });
    fireEvent.click(screen.getByRole("option"));
    expect(onPick).toHaveBeenLastCalledWith(PLA);
    fireEvent.click(screen.getByRole("button", { name: "Change product" }));
    expect(onPick).toHaveBeenLastCalledWith(null);
    expect(combobox()).toBeInTheDocument();
  });
});

describe("Barcode assignment on the print screen", () => {
  it("assigns a barcode to the picked variant, not to a typed number", async () => {
    const calls = mockApi([
      { path: "/labels/templates/", body: [] },
      { path: "/labels/jobs/", body: [] },
      { path: "/labelprint/printers/", body: [] },
      { path: "/labelprint/tasks/", body: [] },
      { path: "/labels/variants/", body: [PLA] },
      { method: "POST", path: "/labels/barcodes/assign/", status: 201, body: { id: 1, variant_id: 3, barcode_type: "ean13", value: "2000000000022", is_primary: true, is_active: true, source: "generated" } },
    ]);
    render(<LabelPrint />);
    const picker = await screen.findByRole("combobox", { name: "Product for barcode" });
    fireEvent.change(picker, { target: { value: "PLA" } });
    fireEvent.click(await screen.findByRole("option", { name: /PLA-BLK/ }));
    fireEvent.click(screen.getByRole("button", { name: "Assign barcode" }));
    expect(await screen.findByText("Barcode 2000000000022 assigned to PLA-BLK.")).toBeInTheDocument();
    await waitFor(() => expect(calls.find((c) => c.path === "/labels/barcodes/assign/")?.body).toEqual({ variant_id: 3 }));
  });
});
