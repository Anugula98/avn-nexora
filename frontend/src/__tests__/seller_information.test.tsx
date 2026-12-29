import { render, screen } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import SellerInformationPage from "@/app/seller-information/page";
import { Footer } from "@/components/layout/Footer";

const seller = {
  company_name: "DEMO Shop", legal_name: "", address: "1 DEMO Road, Bengaluru", state: "Karnataka",
  email: "help@example.com", phone: "+91 00000 00000", support_hours: "", gst_registered: false, gstin: "",
  complaints_name: "", complaints_email: "",
};
const answer = (body: object, status = 200) =>
  vi.stubGlobal("fetch", vi.fn(async () => new Response(JSON.stringify(body), { status })));

afterEach(() => vi.unstubAllGlobals());

it("shows the filled-in details and leaves out the empty ones", async () => {
  answer(seller);
  render(await SellerInformationPage());
  expect(screen.getByText("DEMO Shop")).toBeInTheDocument();
  expect(screen.getByText("Not registered for GST")).toBeInTheDocument();
  expect(screen.getByRole("link", { name: "+91 00000 00000" })).toHaveAttribute("href", "tel:+910000000000");
  for (const name of ["Legal name", "Support hours", "Complaints contact", "Email for complaints"]) {
    expect(screen.queryByText(name)).not.toBeInTheDocument();
  }
});

it("shows the legal name, GSTIN and complaints contact when the shop sends them", async () => {
  answer({
    ...seller, legal_name: "DEMO Person", gst_registered: true, gstin: "29ABCDE1234F1Z5",
    complaints_name: "DEMO Helper", complaints_email: "complaints@example.com",
  });
  render(await SellerInformationPage());
  expect(screen.getByText("DEMO Person")).toBeInTheDocument();
  expect(screen.getByText("Registered, GSTIN 29ABCDE1234F1Z5")).toBeInTheDocument();
  expect(screen.getByText("DEMO Helper")).toBeInTheDocument();
  expect(screen.getByRole("link", { name: "complaints@example.com" })).toHaveAttribute("href", "mailto:complaints@example.com");
});

it("says so when the shop does not answer", async () => {
  answer({}, 500);
  render(await SellerInformationPage());
  expect(screen.getByText("The seller details are currently unavailable")).toBeInTheDocument();
});

it("is linked in the footer once the seller details are filled in", () => {
  const company = { ...seller, city: "", social: [] };
  const { unmount } = render(<Footer company={company} />);
  expect(screen.getByRole("link", { name: "Seller Information" })).toHaveAttribute("href", "/seller-information");
  unmount();
  render(<Footer />);
  expect(screen.queryByRole("link", { name: "Seller Information" })).not.toBeInTheDocument();
});
