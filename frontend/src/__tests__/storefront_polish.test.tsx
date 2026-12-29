import React from "react";
import { fireEvent, render, screen, within } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { ProductCard } from "@/components/catalog/ProductCard";
import { Home3D } from "@/components/home3d/Home3D";
import { Footer } from "@/components/layout/Footer";
import { ProductGallery } from "@/components/media/ProductGallery";
import { StorefrontHome } from "@/components/storefront/StorefrontHome";
import { siteJsonLd } from "@/lib/site";
import { shareMetadata } from "@/services/storefront";
import type { Product } from "@/services/catalog";
import type { Storefront } from "@/services/storefront";

vi.mock("next/navigation", () => ({ useRouter: () => ({ push: vi.fn() }) }));
afterEach(() => vi.unstubAllEnvs());

const noBanners = { hero: [], promo: [], announcement: [] };

const home: Storefront = {
  title: "AVN Nexora", subtitle: "", description: "", seoTitle: "", seoDescription: "",
  announcement: [], navigation: [], footer: [],
  sections: [
    { id: "hero", kind: "hero", title: "Build" },
    { id: "cats", kind: "categories", title: "Categories", layout: "grid", links: [
      { label: "3D Printers", href: "/categories/3d-printers" },
      { label: "Filaments", href: "/shop?product_type=filament" },
      { label: "Own image", href: "/categories/resins", image_url: "https://example.invalid/own.png" },
      { label: "Unknown", href: "/categories/constructor" },
    ] },
  ],
};

describe("footer", () => {
  const groups = [{ label: "CMS group", href: "/cms", children: [] }];

  it("keeps policies, payment methods and the year when the CMS supplies the groups", () => {
    render(<Footer groups={groups} published={["shipping", "terms"]} />);
    expect(screen.getByRole("link", { name: "Shipping Policy" })).toHaveAttribute("href", "/legal/shipping");
    expect(screen.getByRole("link", { name: "Terms & Conditions" })).toHaveAttribute("href", "/legal/terms");
    expect(screen.getByText(/UPI, card/)).toBeInTheDocument();
    expect(screen.getByText(`© ${new Date().getFullYear()} AVN Nexora`)).toBeInTheDocument();
  });

  it("links the warranty policy once it is published", () => {
    const { unmount } = render(<Footer groups={groups} published={["returns"]} />);
    expect(screen.queryByRole("link", { name: "Warranty Policy" })).not.toBeInTheDocument();
    unmount();
    render(<Footer groups={groups} published={["returns", "warranty"]} />);
    expect(screen.getByRole("link", { name: "Warranty Policy" })).toHaveAttribute("href", "/legal/warranty");
  });

  it("shows business details only when they are configured", () => {
    const { unmount } = render(<Footer groups={groups} />);
    expect(screen.queryByText(/GSTIN/)).not.toBeInTheDocument();
    unmount();
    vi.stubEnv("NEXT_PUBLIC_GSTIN", "TEST-GSTIN");
    vi.stubEnv("NEXT_PUBLIC_CONTACT_PHONE", "+91 00000 00000");
    vi.stubEnv("NEXT_PUBLIC_SOCIAL_YOUTUBE", "https://example.invalid/channel");
    render(<Footer groups={groups} />);
    expect(screen.getByText("GSTIN: TEST-GSTIN")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "+91 00000 00000" })).toHaveAttribute("href", "tel:+910000000000");
    // Social media pages come only from the backend.
    expect(screen.queryByRole("list", { name: "Social media" })).not.toBeInTheDocument();
  });

  it("shows the social media pages of the backend, in its order, and the legal name only when it is sent", () => {
    const company = {
      company_name: "Demo Shop", email: "", phone: "", city: "", address: "", gstin: "", support_hours: "",
      social: [
        { kind: "telegram", label: "Telegram", href: "https://t.me/demo" },
        { kind: "", label: "Our forum", href: "https://forum.example" },
      ],
      legal_names: { footer: "", about: "Demo Owner", search: "" },
    };
    const { unmount } = render(<Footer groups={groups} company={company} />);
    const links = within(screen.getByRole("list", { name: "Social media" })).getAllByRole("link");
    expect(links.map((link) => link.getAttribute("aria-label"))).toEqual(["Follow us on Telegram", "Our forum"]);
    expect(screen.queryByText(/Demo Owner/)).not.toBeInTheDocument();
    unmount();
    render(<Footer groups={groups} company={{ ...company, social: [], legal_names: { ...company.legal_names, footer: "Demo Owner" } }} />);
    expect(screen.getByText("Legal name: Demo Owner")).toBeInTheDocument();
    expect(screen.queryByRole("list", { name: "Social media" })).not.toBeInTheDocument();
  });
});

describe("home page", () => {
  it("shows the trust strip on the home page only, and promises free shipping only when configured", () => {
    const { unmount } = render(<StorefrontHome home={home} />);
    expect(screen.queryByText("Secure payments")).not.toBeInTheDocument();
    unmount();
    const { rerender } = render(<Home3D home={home} banners={noBanners} />);
    expect(screen.getByText("Secure payments")).toBeInTheDocument();
    expect(screen.queryByText("Free shipping")).not.toBeInTheDocument();
    vi.stubEnv("NEXT_PUBLIC_FREE_SHIPPING_THRESHOLD", "4999");
    rerender(<Home3D home={{ ...home }} banners={noBanners} />);
    expect(screen.getByText(/On orders above ₹4,999/)).toBeInTheDocument();
  });

  it("shows only pictures set in the backend and reveals one once it has loaded", () => {
    const { container } = render(<StorefrontHome home={home} />);
    const photos = [...container.querySelectorAll<HTMLImageElement>(".store-tile-photo")];
    expect(photos.map((photo) => photo.src)).toEqual([
      "https://example.invalid/own.png",
    ]);
    expect(photos[0]).toHaveAttribute("data-loaded", "false");
    fireEvent.load(photos[0]);
    expect(photos[0]).toHaveAttribute("data-loaded", "true");
    fireEvent.error(photos[0]);
    expect(photos[0]).toHaveAttribute("data-loaded", "false");
  });

  it("takes the link-preview picture from the backend and copes without one", () => {
    const shareImage = { url: "https://example.invalid/share.png", width: 1200, height: 630, alt: "DEMO" };
    const { openGraph, twitter } = shareMetadata({ ...home, shareImage });
    expect(openGraph.images).toEqual([shareImage]);
    expect(twitter.images).toEqual([shareImage]);
    expect(shareMetadata(null).openGraph.images).toEqual([]);
  });

  it("describes the organisation at the site origin, even if the configured URL has a path", () => {
    const [organization, website] = siteJsonLd("https://shop.example/api/v1")["@graph"];
    expect(organization.url).toBe("https://shop.example");
    expect(website["@type"]).toBe("WebSite");
    expect(organization).toMatchObject({ sameAs: undefined, legalName: undefined });
  });

  it("gives search engines the active social media pages of the backend", () => {
    const company = {
      email: "", phone: "", city: "", address: "", gstin: "", support_hours: "",
      social: [{ label: "X", href: "https://x.com/demo" }],
      legal_names: { footer: "Demo Owner", about: "", search: "" },
    };
    const [organization] = siteJsonLd("https://shop.example", "", company)["@graph"];
    expect(organization).toMatchObject({ sameAs: ["https://x.com/demo"], legalName: undefined });
  });
});

describe("product images", () => {
  const product: Product = {
    id: 1, name: "Printer", slug: "printer", product_type: "printer", brand_name: "B", brand_slug: "b",
    category_name: "C", category_slug: "c", short_description: "", is_demo: true, is_bundle: false,
    bundle_discount_percent: "0.00", variants: [], media: [], image_url: "https://example.invalid/p.png",
  };

  it("shows whole product shots and fills the frame for lifestyle photos", () => {
    const { rerender } = render(<ProductCard product={product} />);
    expect(screen.getByRole("img", { name: "Printer" })).toHaveClass("object-contain");
    rerender(<ProductCard product={{ ...product, image_url: "https://example.invalid/lifestyle/p.png" }} />);
    expect(screen.getByRole("img", { name: "Printer" })).toHaveClass("object-cover");
    rerender(<ProductCard product={{ ...product, product_type: "printed_product" }} />);
    expect(screen.getByRole("img", { name: "Printer" })).toHaveClass("object-cover");
  });

  it("uses theme colours in the gallery and marks the selected thumbnail", () => {
    const { container } = render(<ProductGallery productName="P" items={[
      { id: 1, url: "/a.png", alt: "Front" }, { id: 2, url: "/b.png", alt: "Back" },
    ]} />);
    expect(container.innerHTML).not.toMatch(/slate-|bg-white/);
    fireEvent.click(screen.getByRole("button", { name: "Back" }));
    expect(screen.getByRole("button", { name: "Back" })).toHaveAttribute("aria-pressed", "true");
  });
});
