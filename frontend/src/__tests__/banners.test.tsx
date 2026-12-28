import { act, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

const scene = vi.hoisted(() => ({ setTheme: vi.fn(), setColor: vi.fn(), setLayer: vi.fn(), setPlaying: vi.fn(), destroy: vi.fn(), total: 110 }));
const createScene = vi.hoisted(() => {
  // jsdom has no AnimationEvent, and React then listens for an old event name.
  vi.stubGlobal("AnimationEvent", class extends Event {});
  return vi.fn();
});
vi.mock("@/lib/webgl", () => ({ canRun3D: () => true }));
vi.mock("@/lib/whenIdle", () => ({ whenIdle: (run: () => void) => { run(); return () => {}; } }));
vi.mock("@/three/fonts", () => ({ fontsReady: Promise.resolve() }));
vi.mock("@/three/printerScene", () => ({ createPrinterScene: createScene }));

import { AnnouncementBar } from "@/components/banners/AnnouncementBar";
import { PromoRail } from "@/components/banners/PromoRail";
import { Categories } from "@/components/home3d/Categories";
import { FilamentStrip } from "@/components/home3d/FilamentStrip";
import { HomeBanners } from "@/components/home3d/HomeBanners";
import { bannerAnnouncement, getBanners, type Banner } from "@/services/banners";

const banner = (id: number, over: Partial<Banner> = {}): Banner => ({
  id, name: `Banner ${id}`, media: "image", title: `Title ${id}`, text: "Text", video: "",
  buttons: [{ text: `Go ${id}`, link: `/page-${id}` }],
  image: { src: `https://res.cloudinary.com/a/${id}.jpg`, srcset: "", mobileSrcset: "", alt: `Picture ${id}` }, ...over,
});

let calm = false;
beforeEach(() => {
  calm = false;
  createScene.mockReturnValue(scene);
  vi.stubGlobal("matchMedia", (query: string) => ({
    matches: calm && query.includes("reduced-motion"), addEventListener: () => {}, removeEventListener: () => {},
  }));
  vi.stubGlobal("IntersectionObserver", class {
    constructor(private callback: (entries: { isIntersecting: boolean }[]) => void) {}
    observe() { this.callback([{ isIntersecting: true }]); }
    disconnect() {}
  });
  vi.spyOn(HTMLMediaElement.prototype, "play").mockResolvedValue();
  vi.spyOn(HTMLMediaElement.prototype, "pause").mockReturnValue();
});
afterEach(() => {
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
  vi.clearAllMocks();
});

const clock = (container: HTMLElement) => container.querySelector<HTMLElement>(".bn-track > span")!;
const current = () => document.querySelector(".bn-slide:not([inert]) h2")?.textContent;

describe("large banners", () => {
  it("shows the next banner when the bar is full, and starts again after the last", () => {
    const { container } = render(<HomeBanners banners={[banner(1), banner(2)]} />);
    expect(current()).toBe("Title 1");
    expect(clock(container)).toHaveStyle({ animationPlayState: "running" });
    fireEvent.animationEnd(clock(container));
    expect(current()).toBe("Title 2");
    expect(screen.getByRole("button", { name: "Show banner: Banner 2" })).toHaveAttribute("aria-current", "true");
    fireEvent.animationEnd(clock(container));
    expect(current()).toBe("Title 1");
  });

  it("has a light picture for light mode, and stays dark there without one", () => {
    const light = { src: "https://res.cloudinary.com/a/light.jpg", srcset: "", mobileSrcset: "" };
    const both = banner(1);
    const { container } = render(<HomeBanners banners={[{ ...both, image: { ...both.image!, light } }, banner(2)]} />);
    const [first, second] = container.querySelectorAll(".bn-slide");
    expect(first).not.toHaveClass("dark");
    expect(first.querySelector(".bn-on-light img")).toHaveAttribute("src", light.src);
    // Dark is the standard theme: its first picture loads at once, the light one only where it shows.
    expect(first.querySelector(".bn-on-dark img")).toHaveAttribute("loading", "eager");
    expect(first.querySelector(".bn-on-light img")).toHaveAttribute("loading", "lazy");
    expect(second).toHaveClass("dark");
    expect(second.querySelectorAll("img")).toHaveLength(1);
    const controls = container.querySelector(".bn-controls")!;
    expect(controls).not.toHaveClass("dark");
    fireEvent.animationEnd(clock(container));
    expect(controls).toHaveClass("dark");
  });

  it("stands still under the mouse, in a hidden tab and after Pause", () => {
    const { container } = render(<HomeBanners banners={[banner(1), banner(2)]} />);
    const region = screen.getByRole("region", { name: "Banners" });
    const state = () => clock(container).style.animationPlayState;
    fireEvent.pointerOver(region, { pointerType: "mouse" });
    expect(state()).toBe("paused");
    fireEvent.pointerOut(region, { pointerType: "mouse" });
    expect(state()).toBe("running");

    vi.spyOn(document, "hidden", "get").mockReturnValue(true);
    fireEvent(document, new Event("visibilitychange"));
    expect(state()).toBe("paused");
    vi.spyOn(document, "hidden", "get").mockReturnValue(false);
    fireEvent(document, new Event("visibilitychange"));
    expect(state()).toBe("running");

    fireEvent.click(screen.getByRole("button", { name: "Pause banners" }));
    expect(state()).toBe("paused");
    expect(clock(container)).not.toHaveAttribute("data-moves");
    expect(screen.getByRole("button", { name: "Play banners" })).toBeInTheDocument();
  });

  it("never moves by itself for people who want less motion", () => {
    calm = true;
    const { container } = render(<HomeBanners banners={[banner(1), banner(2, { media: "video", video: "/v.mp4" })]} />);
    expect(clock(container)).not.toHaveAttribute("data-moves");
    expect(screen.queryByRole("button", { name: "Pause banners" })).not.toBeInTheDocument();
    expect(container.querySelector("video")).toBeNull();
    fireEvent.click(screen.getByRole("button", { name: "Next banner" }));
    expect(current()).toBe("Title 2");
  });

  it("loads the first picture at once and the others later, and shows one banner without controls", () => {
    const { container, rerender } = render(<HomeBanners banners={[banner(1), banner(2)]} />);
    const [first, second] = container.querySelectorAll("img");
    expect(first).toHaveAttribute("loading", "eager");
    expect(first).toHaveAttribute("fetchpriority", "high");
    expect(second).toHaveAttribute("loading", "lazy");
    rerender(<HomeBanners banners={[banner(1)]} />);
    expect(screen.queryByRole("button")).not.toBeInTheDocument();
  });

  it("uses the phone picture on phones only", () => {
    const image = { src: "https://res.cloudinary.com/a/1.jpg", srcset: "", mobileSrcset: "https://res.cloudinary.com/a/p.jpg 480w", alt: "Spools" };
    const { container } = render(<HomeBanners banners={[banner(1, { image }), banner(2)]} />);
    const sources = container.querySelectorAll("source");
    expect(sources).toHaveLength(1);
    expect(sources[0]).toHaveAttribute("media", "(max-width: 620px)");
  });

  it("can pause a video that is the only banner", () => {
    render(<HomeBanners banners={[banner(1, { media: "video", video: "/v.mp4" })]} />);
    expect(HTMLMediaElement.prototype.play).toHaveBeenCalled();
    vi.mocked(HTMLMediaElement.prototype.pause).mockClear();
    fireEvent.click(screen.getByRole("button", { name: "Pause banners" }));
    expect(HTMLMediaElement.prototype.pause).toHaveBeenCalled();
  });

  it("shows the still of the printer until the printer runs, in the standard colour only", async () => {
    const printer = [banner(1, { media: "printer", image: null })];
    const { container, unmount } = render(<HomeBanners banners={printer} />);
    const still = container.querySelector(".bn-still.bn-on-dark")!;
    expect(container.querySelector(".bn-still.bn-on-light source")).toHaveAttribute("srcset", "/storefront/printer-light.webp");
    expect(still.querySelector("source")).toHaveAttribute("srcset", "/storefront/printer.webp");
    expect(still.querySelector("img")).toHaveAttribute("alt", "");
    await waitFor(() => expect(container.querySelector('[data-hero3d="ready"] > .bn-still')).not.toBeNull()); // CSS hides it here.
    unmount();
    const other = render(<HomeBanners banners={printer} colours={[{ name: "Red", hex: "#ff0000" }]} />);
    expect(other.container.querySelector(".bn-still")).toBeNull();
    await act(async () => {});
  });

  it("downloads the 3D printer only when its banner shows, and stops it afterwards", async () => {
    render(<HomeBanners banners={[banner(1), banner(2, { media: "printer", image: null })]} poster={<i>Poster</i>} />);
    await act(async () => {});
    expect(createScene).not.toHaveBeenCalled();
    fireEvent.click(screen.getByRole("button", { name: "Next banner" }));
    expect(screen.queryByText("Poster")).not.toBeInTheDocument(); // It would flash before the printer.
    await waitFor(() => expect(document.querySelector('[data-hero3d="ready"]')).not.toBeNull());
    expect(createScene).toHaveBeenCalledTimes(1);
    expect(createScene.mock.calls[0][1]).toMatchObject({ theme: "dark" });
    fireEvent.change(screen.getByRole("slider"), { target: { value: "40" } });
    expect(scene.setLayer).toHaveBeenLastCalledWith(40);
    fireEvent.click(screen.getByRole("button", { name: "Resume printing" }));

    fireEvent.click(screen.getByRole("button", { name: "Next banner" }));
    expect(scene.setPlaying).toHaveBeenLastCalledWith(false);
    fireEvent.click(screen.getByRole("button", { name: "Next banner" }));
    expect(scene.setPlaying).toHaveBeenLastCalledWith(true);
    expect(createScene).toHaveBeenCalledTimes(1);
  });
});

describe("the other sections", () => {
  it("makes a small banner a link, or plain when it has no button", () => {
    render(<PromoRail banners={[banner(1), banner(2, { buttons: [] })]} />);
    expect(screen.getAllByRole("link")).toHaveLength(1);
    expect(screen.getByRole("link", { name: /Title 1/ })).toHaveAttribute("href", "/page-1");
  });

  it("shows a message with or without a link", () => {
    const list = { hero: [], promo: [], announcement: [banner(1), banner(2)] };
    const { rerender } = render(<AnnouncementBar item={bannerAnnouncement(list)!} />);
    expect(screen.getByRole("link", { name: "Title 1" })).toHaveAttribute("href", "/page-1");
    rerender(<AnnouncementBar item={bannerAnnouncement({ ...list, announcement: [banner(3, { buttons: [] })] })!} />);
    expect(screen.queryByRole("link")).not.toBeInTheDocument();
    expect(screen.getByText("Title 3")).toBeInTheDocument();
    expect(bannerAnnouncement({ hero: [], promo: [], announcement: [] })).toBeUndefined();
  });

  it("repeats the filament strip only for the eye", () => {
    const { container } = render(<FilamentStrip items={[{ label: "PLA Matte", href: "/categories/pla", hex: "#ff0000" }, { label: "Clear", href: "/categories/petg", hex: "" }]} />);
    expect(screen.getAllByRole("link")).toHaveLength(2);
    expect(container.querySelectorAll("ul").length % 2).toBe(0);
    container.querySelectorAll("ul[aria-hidden] a").forEach((link) => expect(link).toHaveAttribute("tabindex", "-1"));
  });

  it("leaves no empty box on a category without a picture, or with one that fails", () => {
    const { container } = render(<Categories id="c" title="T" items={[
      { label: "Text", href: "/a" }, { label: "Menu", href: "/b", menu_image: "https://res.cloudinary.com/a/m.webp" },
    ]} />);
    const [text, menu] = screen.getAllByRole("listitem");
    expect(text.querySelector(".h3d-category-view")).toBeNull();
    fireEvent.error(within(menu).getByAltText(""));
    expect(container.querySelector("img")).toBeNull();
    expect(menu.querySelector(".h3d-category-still")).toBeEmptyDOMElement();
  });
});

describe("loading the banners", () => {
  it("gives no banners when the request fails, so that the hero shows", async () => {
    vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new Error("down")));
    expect(await getBanners()).toEqual({ hero: [], promo: [], announcement: [] });
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue({ ok: true, json: async () => ({ hero: [banner(1)] }) }));
    expect(await getBanners()).toEqual({ hero: [banner(1)], promo: [], announcement: [] });
    expect(vi.mocked(fetch).mock.calls[0][0]).toMatch(/\/api\/banners\/$/);
  });
});
