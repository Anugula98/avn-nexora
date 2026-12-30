import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import ServicesPage from "@/app/services/page";
import { ServiceEnquiryForm } from "@/components/services/ServiceEnquiryForm";
import { ContactList } from "@/components/contact/ContactList";
import { SocialLinks } from "@/components/contact/SocialLinks";
import { WhatsAppButton } from "@/components/contact/WhatsAppButton";
import { keepClear } from "@/lib/keepClear";
import { helpLink } from "@/components/layout/menu";

let path = "/";
vi.mock("next/navigation", () => ({ usePathname: () => path, notFound: () => { throw new Error("not found"); } }));
afterEach(() => { path = "/"; vi.unstubAllGlobals(); vi.unstubAllEnvs(); });

const chat = { href: "https://wa.me/919876543210?text=Hi", number: "919876543210", message: "Hi" };
const contact = {
  email: "help@example.com", phone: "+91 98765 43210", city: "Bengaluru", address: "1 DEMO Road, Bengaluru 560001",
  gstin: "", support_hours: "Mon–Sat", social: [], whatsapp: chat,
};

it("gives every contact detail the link that opens it", () => {
  render(<ContactList contact={contact} />);
  const href = (name: string) => screen.getByRole("link", { name }).getAttribute("href");
  expect(href("help@example.com")).toBe("mailto:help@example.com");
  expect(href("+91 98765 43210")).toBe("tel:+919876543210");
  expect(href("Chat on WhatsApp")).toBe(chat.href);
  expect(href("1 DEMO Road, Bengaluru 560001")).toContain("google.com/maps/search/?api=1&query=1%20DEMO%20Road");
  expect(screen.getByText("Mon–Sat").closest("a")).toBeNull();
});

it("asks to subscribe on YouTube and only opens the page elsewhere", () => {
  render(<SocialLinks place="footer" items={[
    { kind: "youtube", label: "YouTube", href: "https://www.youtube.com/@demo", follow: "https://www.youtube.com/@demo?sub_confirmation=1" },
    { kind: "instagram", label: "Instagram", href: "https://www.instagram.com/demo" },
  ]} />);
  expect(screen.getByRole("link", { name: "Subscribe on YouTube" })).toHaveAttribute("href", "https://www.youtube.com/@demo?sub_confirmation=1");
  expect(screen.getByRole("link", { name: "Follow us on Instagram" })).toHaveAttribute("href", "https://www.instagram.com/demo");
});

describe("WhatsApp button", () => {
  it("steps aside while the buy buttons are behind it", () => {
    let report: (entries: { isIntersecting: boolean }[]) => void = () => {};
    const disconnect = vi.fn();
    vi.stubGlobal("IntersectionObserver", class {
      constructor(callback: typeof report) { report = callback; }
      observe() {}
      disconnect = disconnect;
    });
    const stop = keepClear(document.createElement("div"));
    report([{ isIntersecting: true }]);
    expect(document.body).toHaveAttribute("data-buying");
    report([{ isIntersecting: true }, { isIntersecting: false }]);
    expect(document.body).not.toHaveAttribute("data-buying");
    report([{ isIntersecting: true }]);
    stop?.();
    expect(disconnect).toHaveBeenCalled();
    expect(document.body).not.toHaveAttribute("data-buying");
    vi.unstubAllGlobals();
  });

  it("names the product on a product page", () => {
    path = "/products/pla";
    render(<WhatsAppButton chat={chat} siteUrl="https://shop.example" />);
    const url = new URL(screen.getByRole("link").getAttribute("href")!);
    expect(url.pathname).toBe("/919876543210");
    expect(url.searchParams.get("text")).toBe("Hi\nhttps://shop.example/products/pla");
  });

  it.each(["/checkout", "/admin/labels"])("stays away from %s", (hidden) => {
    path = hidden;
    render(<WhatsAppButton chat={chat} />);
    expect(screen.queryByRole("link")).not.toBeInTheDocument();
  });

  it("does not show without a number", () => {
    render(<WhatsAppButton chat={null} />);
    expect(screen.queryByRole("link")).not.toBeInTheDocument();
  });
});

it("shows the services that staff offer", async () => {
  vi.stubEnv("NEXT_PUBLIC_API_URL", "https://shop.example/api/v1");
  vi.stubGlobal("fetch", vi.fn(async (url: string) => ({
    ok: true, status: 200,
    json: async () => url.includes("/services/") ? {
      title: "Services", seoTitle: "", seoDescription: "", heroTitle: "Parts from your idea", heroText: "", heroPicture: null,
      services: [{ title: "Prototypes", text: "Check the fit.", link_label: "Print one", href: "/custom-print", picture: null }, {
        title: "Small batches", text: "Many of one.\n\nFor teams.", link_label: "Ask", href: "/b2b", picture: null, materials: ["PETG"],
        pictures: [{ src: "/media/a.jpg", srcset: "/media/a.jpg 960w", alt: "Twelve grey brackets" }],
      }],
      steps: [{ title: "Send your file", text: "STL or STEP." }],
    } : { contact },
  })));
  render(await ServicesPage());
  expect(screen.getByRole("heading", { level: 1, name: "Parts from your idea" })).toBeInTheDocument();
  expect(screen.getByRole("link", { name: "Print one: Prototypes" })).toHaveAttribute("href", "/custom-print");
  expect(screen.getByRole("link", { name: "Small batches" })).toHaveAttribute("href", "#small-batches");
  expect(screen.getByText("For teams.")).toBeInTheDocument();
  expect(screen.getByText("PETG")).toBeInTheDocument();
  expect(screen.getByRole("img", { name: "Twelve grey brackets" })).toHaveAttribute("srcset", "https://shop.example/media/a.jpg 960w");
  expect(screen.getAllByRole("heading", { name: "Our prints" })).toHaveLength(1);
  expect(screen.getByRole("link", { name: "Ask on WhatsApp" })).toHaveAttribute("href", chat.href);
  expect(screen.getByText("Send your file")).toBeInTheDocument();
});

it("no longer sends visitors of a category to Compare", () => {
  expect(helpLink({ label: "Filaments", href: "/categories/filaments" }).href).toBe("/support");
});

it("sends a question about a service as a support ticket", async () => {
  const post = vi.fn<(url: string, init?: RequestInit) => Promise<Response>>(async () => new Response(
    JSON.stringify({ ticket_number: "T-1", status: "open", message: "Received." }),
    { status: 201, headers: { "Content-Type": "application/json" } },
  ));
  vi.stubGlobal("fetch", post);
  render(<ServiceEnquiryForm services={["Small batches"]} />);
  const type = (label: string, value: string) => fireEvent.change(screen.getByLabelText(label), { target: { value } });
  type("Your name", "Demo Buyer");
  type("Email", "buyer@example.com");
  type("Company (optional)", "Demo Works");
  type("Service", "Small batches");
  type("Message", "Twelve brackets in PETG, please.");
  fireEvent.submit(screen.getByRole("form", { name: "Ask about your project" }));
  await waitFor(() => expect(screen.getByText("Received. Reference: T-1")).toBeInTheDocument());
  const call = post.mock.calls.find(([url]) => url.includes("/cms/contact/"))!;
  expect(JSON.parse(String(call[1]?.body))).toMatchObject({
    topic: "custom_print", subject: "Service: Small batches", message: "Company: Demo Works\n\nTwelve brackets in PETG, please.",
  });
  expect(screen.getByLabelText("Message")).toHaveValue("");
});
