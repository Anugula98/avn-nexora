import fs from "node:fs";
import path from "node:path";
import type { FormEvent } from "react";
import { act, fireEvent, render, screen, within } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { StatusBadge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Field } from "@/components/ui/field";
import { icons } from "@/components/ui/icons";
import { Input } from "@/components/ui/input";
import { pageNumbers, Pagination } from "@/components/ui/pagination";
import { Price } from "@/components/ui/price";
import { QuantityStepper } from "@/components/ui/quantity-stepper";
import { Tabs } from "@/components/ui/tabs";
import { toast, Toaster } from "@/components/ui/toast";

const SRC = path.resolve(__dirname, "..");
const sources = fs.readdirSync(SRC, { recursive: true, encoding: "utf8" })
  .map((name) => name.replaceAll("\\", "/"))
  .filter((name) => name.endsWith(".tsx") && !name.startsWith("__tests__"));
const read = (name: string) => fs.readFileSync(path.join(SRC, name), "utf8");

describe("design rules", () => {
  it("takes every icon from the one list, in three sizes", () => {
    expect(sources.filter((name) => read(name).includes('from "lucide-react"'))).toEqual([]);
    const sizes = sources.flatMap((name) => [...read(name).matchAll(/<(?:icons\.\w+|Icon)\b[^>]*size=\{(\d+)\}/g)].map((m) => `${name}: ${m[1]}`));
    expect(sizes.length).toBeGreaterThan(20);
    expect(sizes.filter((size) => !/: (16|20|24)$/.test(size))).toEqual([]);
  });

  it("gives every meaning its own icon", () => {
    const all = Object.values(icons);
    expect(new Set(all).size).toBe(all.length);
  });

  it("keeps fixed colours out of the shared components", () => {
    const fixed = /#[0-9a-fA-F]{3,8}\b|\b(?:red|green|emerald|amber|cyan|neutral|slate|gray)-\d{2,3}\b/;
    expect(sources.filter((name) => name.startsWith("components/ui/") && fixed.test(read(name)))).toEqual([]);
  });
});

describe("Button", () => {
  it("keeps the keyboard focus while it is loading, and blocks clicks and the form", () => {
    const onClick = vi.fn();
    const onSubmit = vi.fn((event: FormEvent) => event.preventDefault());
    const form = (loading: boolean) => (
      <form onSubmit={onSubmit}><Button type="submit" loading={loading} onClick={onClick}>Save</Button></form>
    );
    const { rerender } = render(form(false));
    const button = screen.getByRole("button", { name: "Save" });
    button.focus();
    rerender(form(true));
    expect(button).toHaveFocus();
    expect(button).toBeEnabled(); // browsers take the focus away from a disabled button
    expect(button).toHaveAttribute("aria-disabled", "true");
    fireEvent.click(button);
    expect(onClick).not.toHaveBeenCalled();
    expect(onSubmit).not.toHaveBeenCalled();
    rerender(form(false));
    fireEvent.click(button);
    expect(onClick).toHaveBeenCalledOnce();
    expect(onSubmit).toHaveBeenCalledOnce();
  });
});

describe("QuantityStepper", () => {
  it("reports a typed number once and keeps it in range", () => {
    const onChange = vi.fn();
    render(<QuantityStepper label="Quantity" value={2} max={10} onChange={onChange} />);
    const box = screen.getByRole("textbox", { name: "Quantity" });
    fireEvent.change(box, { target: { value: "1" } });
    fireEvent.change(box, { target: { value: "15" } });
    expect(onChange).not.toHaveBeenCalled();
    fireEvent.keyDown(box, { key: "Enter" });
    fireEvent.blur(box);
    expect(onChange.mock.calls).toEqual([[10]]);
  });

  it("goes back to the last quantity when the box is left empty", () => {
    const onChange = vi.fn();
    render(<QuantityStepper label="Quantity" value={2} onChange={onChange} />);
    const box = screen.getByRole("textbox", { name: "Quantity" });
    fireEvent.change(box, { target: { value: "" } });
    fireEvent.blur(box);
    expect(box).toHaveValue("2");
    expect(onChange).not.toHaveBeenCalled();
  });

  it("stops at the smallest and largest quantity", () => {
    const onChange = vi.fn();
    const { rerender } = render(<QuantityStepper label="Quantity" value={1} max={2} onChange={onChange} />);
    expect(screen.getByRole("button", { name: "Decrease quantity" })).toBeDisabled();
    fireEvent.click(screen.getByRole("button", { name: "Increase quantity" }));
    expect(onChange).toHaveBeenCalledWith(2);
    rerender(<QuantityStepper label="Quantity" value={2} max={2} onChange={onChange} />);
    expect(screen.getByRole("button", { name: "Increase quantity" })).toBeDisabled();
  });
});

describe("Price", () => {
  it("uses Indian grouping and shows the price with GST first", () => {
    const { container } = render(<Price amount="2811.00" gstRate="18.00" mrp="5999.00" prior="3000.00" />);
    expect(container).toHaveTextContent("₹3,316.98 incl. GST 6% off MRP ₹5,999 (incl. of all taxes) ₹2,811 + 18% GST");
  });

  it("hides an MRP that is no higher than the price", () => {
    const { container } = render(<Price amount="100" gstRate="18" mrp="118" />);
    expect(container).not.toHaveTextContent("MRP");
  });
});

it("numbers pages around the current one", () => {
  expect(pageNumbers(1, 1)).toEqual([1]);
  expect(pageNumbers(4, 5)).toEqual([1, 2, 3, 4, 5]);
  expect(pageNumbers(6, 12)).toEqual([1, null, 5, 6, 7, null, 12]);
});

it("marks the current page and leaves out links that go nowhere", () => {
  render(<Pagination page={1} pages={3} href={(page) => `/shop?page=${page}`} />);
  expect(screen.getByRole("link", { name: "Page 1" })).toHaveAttribute("aria-current", "page");
  expect(screen.queryByRole("link", { name: "Previous page" })).toBeNull();
  expect(screen.getByRole("link", { name: "Next page" })).toHaveAttribute("href", "/shop?page=2");
});

it("shows a status as words", () => {
  render(<StatusBadge status="pending_payment" />);
  expect(screen.getByText("Pending payment")).toBeInTheDocument();
});

it("joins a field with its label and error", () => {
  render(<Field label="PIN code" error="Enter 6 digits."><Input /></Field>);
  const box = screen.getByRole("textbox", { name: "PIN code" });
  expect(box).toBeInvalid();
  expect(box).toHaveAccessibleDescription("Enter 6 digits.");
});

it("moves between tabs with the arrow keys", () => {
  render(<Tabs label="Product details" items={[
    { id: "a", label: "Overview", content: "First" }, { id: "b", label: "Specifications", content: "Second" },
  ]} />);
  fireEvent.keyDown(screen.getByRole("tab", { name: "Overview" }), { key: "ArrowLeft" });
  const tab = screen.getByRole("tab", { name: "Specifications" });
  expect(tab).toHaveFocus();
  expect(tab).toHaveAttribute("aria-selected", "true");
  expect(screen.getByRole("tabpanel")).toHaveTextContent("Second");
});

describe("toast", () => {
  afterEach(() => { vi.useRealTimers(); });

  it("shows a message, then removes it", () => {
    vi.useFakeTimers();
    const { container } = render(<Toaster />);
    act(() => toast({ text: "Added to cart", link: { label: "View cart", href: "/cart" } }));
    const region = container.querySelector<HTMLElement>("[aria-live=polite]")!;
    expect(region).toHaveTextContent("Added to cart");
    expect(within(region).getByRole("link", { name: "View cart" })).toHaveAttribute("href", "/cart");
    act(() => { vi.advanceTimersByTime(6000); });
    expect(region).toBeEmptyDOMElement();
  });
});
