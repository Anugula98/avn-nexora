import { act, fireEvent, render, screen, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { MenuBar } from "@/components/layout/MenuBar";
import { MobileMenu } from "@/components/layout/MobileMenu";
import { tidyMenu } from "@/components/layout/menu";
import type { StorefrontLink } from "@/services/storefront";

const petg: StorefrontLink = {
  label: "PETG", href: "/categories/petg", description: "Tough prints",
  menu_image: "https://res.cloudinary.com/shop/petg.webp", menu_turntable: "https://res.cloudinary.com/shop/petg-strip.webp",
};
const links: StorefrontLink[] = [
  { label: "Shop", href: "/shop", children: [{ label: "Filaments", href: "/categories/filaments" }] },
  { label: "Filaments", href: "/categories/filaments", children: [petg, { label: "Resin Tanks", href: "/categories/tanks", menu_image: "https://res.cloudinary.com/shop/tanks.webp" }] },
  { label: "Corporate Orders", href: "/b2b" },
  { label: "Support", href: "/support", children: [{ label: "Order History", href: "/orders" }] },
];

let calm = false;
beforeEach(() => {
  calm = false;
  vi.useFakeTimers();
  vi.stubGlobal("matchMedia", (query: string) => ({ matches: calm && query.includes("reduced-motion") }));
});
afterEach(() => { vi.useRealTimers(); vi.unstubAllGlobals(); });

const button = (name: string) => screen.getByRole("button", { name: `${name} menu` });
const panel = (name: string) => document.getElementById(button(name).getAttribute("aria-controls")!)!;
const wait = (ms: number) => act(() => { vi.advanceTimersByTime(ms); });
const mouse = { pointerType: "mouse" };

/** jsdom has no PointerEvent fields in fireEvent, so they are set by hand. */
function pointer(type: "pointerover" | "pointerout" | "pointermove", target: Element, init: Record<string, unknown> = mouse) {
  const event = new MouseEvent(type, { bubbles: true, ...init });
  Object.defineProperty(event, "pointerType", { value: init.pointerType });
  act(() => { target.dispatchEvent(event); });
}

describe("menu bar", () => {
  it("opens on hover after a short moment and closes 250 ms after the mouse leaves", () => {
    render(<MenuBar links={links} />);
    pointer("pointerover", button("Filaments"));
    expect(button("Filaments")).toHaveAttribute("aria-expanded", "false");
    wait(100);
    expect(panel("Filaments")).toBeVisible();
    // The click of the same mouse does not close it again; the next one does.
    fireEvent.click(button("Filaments"));
    expect(panel("Filaments")).toBeVisible();
    pointer("pointerout", button("Filaments"), { ...mouse, relatedTarget: document.body });
    wait(200);
    expect(panel("Filaments")).toBeVisible();
    wait(60);
    expect(panel("Filaments")).not.toBeVisible();
  });

  it("stays on its panel when the mouse crosses another item on the way down", () => {
    render(<MenuBar links={links} />);
    fireEvent.click(button("Shop"));
    pointer("pointerover", button("Filaments"), { ...mouse, relatedTarget: button("Shop") });
    wait(100);
    pointer("pointerover", panel("Shop"), { ...mouse, relatedTarget: button("Filaments") });
    wait(1000);
    expect(panel("Shop")).toBeVisible();
    expect(panel("Filaments")).not.toBeVisible();
  });

  it("ignores hover from a finger and toggles on each tap", () => {
    render(<MenuBar links={links} />);
    pointer("pointerover", button("Shop"), { pointerType: "touch" });
    wait(500);
    expect(panel("Shop")).not.toBeVisible();
    fireEvent.click(button("Shop"));
    expect(panel("Shop")).toBeVisible();
    fireEvent.click(button("Shop"));
    expect(panel("Shop")).not.toBeVisible();
  });

  it("closes on Escape with the focus on its item, on a click outside and after a link", () => {
    render(<MenuBar links={links} />);
    fireEvent.click(button("Support"));
    const orders = within(panel("Support")).getByRole("link", { name: "Order History" });
    orders.focus();
    fireEvent.keyDown(orders, { key: "Escape" });
    expect(panel("Support")).not.toBeVisible();
    expect(button("Support")).toHaveFocus();

    fireEvent.click(button("Support"));
    fireEvent.click(document.body);
    expect(panel("Support")).not.toBeVisible();

    fireEvent.click(button("Support"));
    orders.addEventListener("click", (event) => event.preventDefault());
    fireEvent.click(orders);
    expect(panel("Support")).not.toBeVisible();
  });

  it("keeps the page of every group, and plain links stay links", () => {
    render(<MenuBar links={links} />);
    expect(screen.getByRole("link", { name: "Corporate Orders" })).toHaveAttribute("href", "/b2b");
    fireEvent.click(button("Shop"));
    expect(screen.getByRole("link", { name: "View all products" })).toHaveAttribute("href", "/shop");
    fireEvent.click(button("Filaments"));
    expect(screen.getByRole("link", { name: "View all filaments" })).toHaveAttribute("href", "/categories/filaments");
    fireEvent.click(button("Support"));
    expect(screen.getByRole("link", { name: "Support" })).toHaveAttribute("href", "/support");
  });

  it("downloads pictures only when they are needed, and shows the still until its strip is there", () => {
    render(<MenuBar links={links} />);
    expect(document.querySelectorAll("img")).toHaveLength(0);
    // From the keyboard: stills only.
    fireEvent.click(button("Filaments"));
    expect(document.querySelectorAll(".menu-still")).toHaveLength(2);
    expect(document.querySelectorAll(".menu-strip")).toHaveLength(0);
    pointer("pointerover", button("Filaments"));
    const strip = document.querySelector(".menu-strip")!;
    expect(strip).toHaveAttribute("src", petg.menu_turntable);
    expect(document.querySelectorAll(".menu-strip")).toHaveLength(1); // the other card has none
    expect(strip.parentElement).not.toHaveAttribute("data-turns");
    fireEvent.load(strip);
    expect(strip.parentElement).toHaveAttribute("data-turns");
  });

  it("turns the pictures to the mouse and tilts the card under it", () => {
    render(<MenuBar links={links} />);
    fireEvent.click(button("Filaments"));
    pointer("pointerover", button("Filaments"));
    const strip = document.querySelector<HTMLElement>(".menu-strip")!;
    Object.defineProperty(panel("Filaments"), "clientWidth", { value: 1000 });
    const card = strip.closest("li")!;
    card.getBoundingClientRect = () => ({ left: 0, top: 0, width: 200, height: 300 }) as DOMRect;
    pointer("pointermove", card, { ...mouse, clientX: 200, clientY: 0 });
    expect(card.querySelector("a")!.style.transform).toContain("rotateX(5deg) rotateY(7deg)");
    expect(strip.style.transform).toBe(`translateX(${-600 / 11}%)`);
    pointer("pointermove", panel("Filaments"), { ...mouse, clientX: 1000, clientY: 0 });
    expect(strip.style.transform).toBe(`translateX(${-1000 / 11}%)`);
    pointer("pointerout", card, { ...mouse, relatedTarget: panel("Filaments") });
    expect(card.querySelector("a")!.style.transform).toBe("");
  });

  it("does not turn, tilt or download strips when motion is turned off", () => {
    calm = true;
    render(<MenuBar links={links} />);
    pointer("pointerover", button("Filaments"));
    wait(100);
    const card = panel("Filaments").querySelector("li")!;
    pointer("pointermove", card, { ...mouse, clientX: 50, clientY: 50 });
    expect(card.querySelector("a")!.style.transform).toBe("");
    expect(document.querySelectorAll(".menu-strip")).toHaveLength(0);
    expect(document.querySelectorAll(".menu-still")).toHaveLength(2);
  });

  it("shows a category without a picture as text", () => {
    render(<MenuBar links={links} />);
    fireEvent.click(button("Shop"));
    const card = within(panel("Shop")).getByRole("link", { name: "Filaments" });
    expect(card.querySelector(".menu-model")).toBeNull();
  });
});

describe("phone menu", () => {
  it("opens one group at a time, with stills and never a strip", () => {
    render(<MobileMenu links={links} onNavigate={() => {}} />);
    expect(document.querySelectorAll("img")).toHaveLength(0);
    fireEvent.click(button("Filaments"));
    expect([...document.querySelectorAll("img")].map((image) => image.getAttribute("src"))).toEqual([
      petg.menu_image, "https://res.cloudinary.com/shop/tanks.webp",
    ]);
    expect(screen.getByRole("link", { name: "View all filaments" })).toBeVisible();
    fireEvent.click(button("Support"));
    expect(button("Filaments")).toHaveAttribute("aria-expanded", "false");
    expect(screen.getByRole("link", { name: "Order History" })).toBeVisible();
  });
});

it("makes Shop a plain link while its only category stands beside it", () => {
  const [shop, filaments] = tidyMenu(links);
  expect(shop.children).toEqual([]);
  expect(filaments.children).toHaveLength(2);
  const two = [{ ...links[0], children: [...links[0].children!, { label: "Printers", href: "/categories/printers" }] }, ...links.slice(1)];
  expect(tidyMenu(two)[0].children).toHaveLength(2);
  expect(tidyMenu(links.slice(0, 1))[0].children).toHaveLength(1); // the category is nowhere else in the bar
});
