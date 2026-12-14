import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { ProductCard } from "@/components/catalog/ProductCard";
import { CloudinaryImage } from "@/components/media/CloudinaryImage";
import { FallbackImage } from "@/components/media/FallbackImage";
import { ReturnRequestForm } from "@/components/storefront/ReturnRequestForm";
import type { Product } from "@/services/catalog";
import { apiRequest } from "@/services/api";

vi.mock("@/services/api", async (original) => ({
  ...(await original<typeof import("@/services/api")>()),
  apiRequest: vi.fn(),
}));
const api = vi.mocked(apiRequest);

beforeEach(() => api.mockReset());
afterEach(cleanup);

describe("pictures while Cloudinary is down", () => {
  it("replaces a picture that does not load and tries a new address again", () => {
    const { rerender } = render(<FallbackImage src="/a.png" alt="Printer" fallback={<p>No picture</p>} />);
    fireEvent.error(screen.getByAltText("Printer"));
    expect(screen.queryByAltText("Printer")).toBeNull();
    expect(screen.getByText("No picture")).toBeTruthy();
    rerender(<FallbackImage src="/b.png" alt="Printer" fallback={<p>No picture</p>} />);
    expect(screen.getByAltText("Printer").getAttribute("src")).toBe("/b.png");
  });

  it("shows the named placeholder for library pictures", () => {
    render(<CloudinaryImage src="https://res.cloudinary.com/x/image/upload/a.jpg" alt="Resin" width={1} height={1} />);
    fireEvent.error(screen.getByAltText("Resin"));
    expect(screen.getByRole("img", { name: "Resin" }).tagName).toBe("DIV");
  });

  it("keeps the product card usable", () => {
    const product = {
      id: 1, name: "PLA", slug: "pla", product_type: "filament", brand_name: "B", category_name: "C",
      short_description: "", thumbnail_url: "/t.png", image_url: "/i.png", media: [],
      variants: [{ id: 1, price_inr: "100.00", mrp_inr: null, stock_status: "in_stock" }],
    } as unknown as Product;
    render(<ProductCard product={product} />);
    fireEvent.error(screen.getByAltText("PLA"));
    expect(screen.queryByAltText("PLA")).toBeNull();
    expect(screen.getByRole("heading", { name: "PLA" })).toBeTruthy();
  });
});

describe("return photos", () => {
  const lines = [{ id: 7, variant_id: 3, name: "Nozzle", variant_title: "0.4", quantity: 1 }];
  const photo = (name: string) => new File(["x"], name, { type: "image/png" });

  function fill(files: File[]) {
    render(<ReturnRequestForm order={5} lines={lines} />);
    fireEvent.change(screen.getByLabelText(/Nozzle/), { target: { value: "1" } });
    fireEvent.change(screen.getByLabelText("Reason"), { target: { value: "defective" } });
    const input = screen.getByLabelText(/Photos of the problem/);
    fireEvent.change(input, { target: { files } });
    fireEvent.submit(input.closest("form")!);
  }

  it("uploads each photo to the new return", async () => {
    api.mockResolvedValue({ id: 9 });
    fill([photo("a.png"), photo("b.png")]);
    await waitFor(() => expect(screen.getByRole("status").textContent).toBe("Return request #9 was submitted for review."));
    expect(api.mock.calls.map((call) => call[0])).toEqual(["/returns/", "/returns/9/photos/", "/returns/9/photos/"]);
    expect((api.mock.calls[2][1]?.body as FormData).get("file")).toMatchObject({ name: "b.png" });
  });

  it("says so when the return is saved but a photo is not", async () => {
    api.mockResolvedValueOnce({ id: 9 }).mockRejectedValueOnce(new Error("File storage is temporarily unavailable."));
    fill([photo("a.png")]);
    await waitFor(() => expect(screen.getByRole("status").textContent).toMatch(/#9 was submitted.*a\.png: File storage/));
  });

  it("refuses too many photos before anything is sent", async () => {
    fill(Array.from({ length: 6 }, (_, i) => photo(`${i}.png`)));
    expect((await screen.findByRole("alert")).textContent).toMatch(/at most 5 photos/);
    expect(api).not.toHaveBeenCalled();
  });
});
