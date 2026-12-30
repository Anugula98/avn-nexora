import React from "react";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { describe, expect, it, vi, beforeEach } from "vitest";
import { StorefrontHome } from "@/components/storefront/StorefrontHome";

import { SignInForm } from "@/components/account/SignInForm";
import { ProductChoice } from "@/components/catalog/ProductChoice";
import { ProductInteractive } from "@/components/catalog/ProductInteractive";
import { SpecTables } from "@/components/catalog/SpecTables";
import { Header } from "@/components/layout/Header";
import { ThemeProvider } from "@/components/layout/ThemeProvider";
import type { Product } from "@/services/catalog";

vi.mock("next/navigation", () => ({
  usePathname: () => "/",
  useRouter: () => ({ push: vi.fn() }),
  useSearchParams: () => new URLSearchParams(),
}));

describe("AVN Nexora Frontend Phase 0 & 1", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
    document.documentElement.className = "dark";
    window.localStorage.clear();
  });

  it("renders editor-provided storefront headings and links", () => {
    render(<StorefrontHome home={{
      title: "AVN Nexora", subtitle: "", description: "", seoTitle: "", seoDescription: "",
      announcement: [], navigation: [], footer: [],
      sections: [{ id: "hero", kind: "hero", title: "Build your next idea",
        links: [{ label: "Explore the catalog", href: "/shop" }] }],
    }} />);
    expect(screen.getByRole("heading", { level: 1 })).toHaveTextContent("Build your next idea");
    expect(screen.getByRole("link", { name: /Explore the catalog/i })).toHaveAttribute("href", "/shop");
  });

  it("toggles between dark and light theme", () => {
    render(
      <ThemeProvider>
        <Header />
      </ThemeProvider>
    );
    const toggleBtn = screen.getByRole("button", { name: /Switch to light theme/i });
    fireEvent.click(toggleBtn);
    expect(document.documentElement.classList.contains("dark")).toBe(false);
    expect(screen.getByRole("button", { name: /Switch to dark theme/i })).toBeInTheDocument();
  });

  it("surfaces API errors on login failure", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockImplementation((url: string) => {
        if (url.includes("/auth/csrf/")) {
          return Promise.resolve(new Response(JSON.stringify({ detail: "ok" }), { status: 200 }));
        }
        return Promise.resolve(
          new Response(JSON.stringify({ detail: "Invalid email or password." }), { status: 400 })
        );
      })
    );

    render(<SignInForm next="/account" />);
    fireEvent.change(screen.getByLabelText(/Email/i), { target: { value: "bad@avnnexora.in" } });
    fireEvent.change(screen.getByLabelText("Password"), { target: { value: "WrongPass123" } });
    fireEvent.click(screen.getByRole("button", { name: /Sign In/i }));

    await waitFor(() => {
      expect(screen.getByRole("alert")).toHaveTextContent("Email or password is not right.");
    });
  });

  it("switches SKU, price, and stock when selecting filament colour swatch", () => {
    const filamentProduct: Product = {
      id: 10,
      name: "eSUN PLA+ 1.75mm",
      slug: "esun-pla-plus",
      product_type: "filament",
      brand_name: "eSUN",
      brand_slug: "esun",
      category_name: "Filaments",
      category_slug: "filaments",
      short_description: "PLA+ 1kg",
      is_demo: true,
      is_bundle: false,
      bundle_discount_percent: "0.00",
      media: [],
      variants: [
        {
          id: 101,
          sku: "FIL-BLK",
          title: "Graphite Black",
          price_inr: "1299.00",
          gst_rate: "18.00",
          hsn_code: "3916",
          colour: "Black",
          colour_hex: "#121316",
          material: "PLA+",
          is_active: true,
          stock_status: "in_stock",
          low_stock_count: null,
        },
        {
          id: 102,
          sku: "FIL-CYN",
          title: "Electric Cyan",
          price_inr: "1399.00",
          gst_rate: "18.00",
          hsn_code: "3916",
          colour: "Cyan",
          colour_hex: "#00E5FF",
          material: "PLA+",
          is_active: true,
          stock_status: "out_of_stock",
          low_stock_count: null,
        },
      ],
    };

    render(<ProductChoice product={filamentProduct}><ProductInteractive product={filamentProduct} /><SpecTables /></ProductChoice>);
    expect(screen.getByText("₹1,532.82")).toBeInTheDocument();
    expect(screen.getByText("FIL-BLK")).toBeInTheDocument();
    expect(screen.getByText(/^In stock\./)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Buy now" })).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "Cyan, out of stock" }));
    expect(screen.getByText("₹1,650.82")).toBeInTheDocument();
    expect(screen.getByText("FIL-CYN")).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "Cyan is out of stock" })).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /Add to cart|Buy now|Check/ })).not.toBeInTheDocument();
    expect(window.location.search).toBe("?sku=FIL-CYN");
  });
});
