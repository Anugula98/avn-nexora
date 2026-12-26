import { fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import AboutPage from "@/app/about/page";
import { ContactInquiryForm } from "@/components/about/ContactInquiryForm";
import { apiRequest } from "@/services/api";

vi.mock("@/services/api", async (original) => ({
  ...(await original<typeof import("@/services/api")>()),
  apiRequest: vi.fn(),
}));

afterEach(() => {
  vi.mocked(apiRequest).mockReset();
  vi.unstubAllGlobals();
});

describe("AboutPage", () => {
  it("shows the words from Wagtail, the counted numbers and the contact details", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue({
        ok: true,
        json: async () => ({
          title: "About AVN Nexora",
          tagline: "PRINT • INNOVATE • EXPLORE",
          subtitle: "3D printing hardware and manufacturing.",
          story: "Custom story from backend.",
          seo_title: "About Us | AVN Nexora",
          seo_description: "About AVN Nexora.",
          canonical_url: "/about",
          contact: {
            email: "hello@avnnexora.example",
            phone: "+91 98765 43210",
            city: "Bengaluru, India",
            address: "Plot 42, Tech Park",
            gstin: "29ABCDE1234F1Z5",
            support_hours: "Mon–Sat, 9:30 AM – 6:30 PM IST",
            social: [{ label: "LinkedIn", href: "https://linkedin.com/company/avn-nexora" }],
          },
          capabilities: [
            {
              icon: "printers",
              title: "3D Printers & Hardware",
              description: "Curated desktop printers.",
              href: "/shop",
            },
          ],
          highlights: [
            {
              icon: "delivery",
              title: "Pan-India Delivery",
              description: "Tracked dispatch across India.",
            },
          ],
          stats: [{ label: "Products in catalog", value: "24" }],
          page: {
            seo_title: "", seo_description: "", hero_title: "From a spool to a part", hero_text: "Lead text.", hero_picture: null,
            who_title: "Who we are", who_html: "<p>Custom story from backend.</p>", who_picture: null, points: ["A clear point"],
            services: [{ title: "Filament", text: "In packs.", link_label: "See filaments", href: "/shop", picture: null }],
          },
        }),
      }),
    );

    const ui = await AboutPage();
    render(ui);

    expect(screen.getByRole("heading", { level: 1, name: "From a spool to a part" })).toBeInTheDocument();
    expect(screen.getByText("Custom story from backend.")).toBeInTheDocument();
    expect(screen.getByText("24")).toBeInTheDocument();
    expect(screen.getByText("Products in catalog")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "hello@avnnexora.example" })).toHaveAttribute(
      "href",
      "mailto:hello@avnnexora.example",
    );
    expect(screen.getByRole("link", { name: "+91 98765 43210" })).toHaveAttribute(
      "href",
      "tel:+919876543210",
    );
    expect(screen.getByText("A clear point")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: /See filaments/ })).toHaveAttribute("href", "/shop");
    expect(screen.getByText(/Bengaluru, India\s+Plot 42, Tech Park/)).toBeInTheDocument();
    expect(screen.getByText("29ABCDE1234F1Z5")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "LinkedIn" })).toHaveAttribute(
      "href",
      "https://linkedin.com/company/avn-nexora",
    );
  });

  it("shows unavailable state when backend API fails without hardcoded fallback", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue({
        ok: false,
        status: 503,
      }),
    );

    const ui = await AboutPage();
    render(ui);

    expect(screen.getByText("About information is currently unavailable")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Go to Support" })).toHaveAttribute("href", "/support");
  });
});

describe("ContactInquiryForm", () => {
  it("submits inquiry and displays ticket reference", async () => {
    vi.mocked(apiRequest).mockResolvedValue({
      ticket_number: "SUP-20261218-ABCD1234",
      status: "open",
      message: "Thank you for reaching out. Our team has received your inquiry.",
    });

    render(<ContactInquiryForm />);

    fireEvent.change(screen.getByLabelText("Your name"), { target: { value: "Asha Rao" } });
    fireEvent.change(screen.getByLabelText("Email"), {
      target: { value: "asha@example.com" },
    });
    fireEvent.change(screen.getByLabelText("Topic"), { target: { value: "b2b" } });
    fireEvent.change(screen.getByLabelText("Subject"), {
      target: { value: "Bulk order inquiry" },
    });
    fireEvent.change(screen.getByLabelText("Message"), {
      target: { value: "We need 50 spools of PLA+ per month." },
    });
    fireEvent.click(screen.getByRole("button", { name: "Send message" }));

    expect(
      await screen.findByText(/Reference: SUP-20261218-ABCD1234/),
    ).toBeInTheDocument();
    expect(apiRequest).toHaveBeenCalledWith("/cms/contact/", {
      method: "POST",
      body: JSON.stringify({
        name: "Asha Rao",
        email: "asha@example.com",
        phone: "",
        topic: "b2b",
        subject: "Bulk order inquiry",
        message: "We need 50 spools of PLA+ per month.",
      }),
    });
  });
});
