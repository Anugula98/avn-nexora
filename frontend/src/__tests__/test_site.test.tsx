import { render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import robots from "@/app/robots";
import { TestSiteNotice } from "@/components/layout/TestSiteNotice";
import { isTestSite } from "@/lib/testSite";
import nextConfig from "../../next.config";

const RENDER = "https://avn-nexora-frontend.onrender.com";
const robotsHeader = async () =>
  (await nextConfig.headers!()).flatMap((rule) => rule.headers).find((h) => h.key === "X-Robots-Tag")?.value;

describe("copies of the shop for development and tests", () => {
  afterEach(() => vi.unstubAllEnvs());

  it.each([
    [{ NEXT_PUBLIC_SITE_URL: RENDER }, true],
    [{ NEXT_PUBLIC_SITE_URL: "https://avn-nexora-vo5q.vercel.app/" }, true],
    [{ VERCEL: "1" }, true],
    [{ RENDER: "true" }, true],
    [{ NEXT_PUBLIC_SITE_URL: "https://avnnexora.com" }, false],
    [{ NEXT_PUBLIC_SITE_URL: "https://avnnexora.com", RENDER: "true" }, false],
    [{ NEXT_PUBLIC_SITE_URL: "https://onrender.com.example" }, false],
    [{ NEXT_PUBLIC_SITE_URL: "no address" }, false],
    [{}, false],
  ])("%o: %s", (env, expected) => {
    expect(isTestSite(env)).toBe(expected);
  });

  it("keeps a copy out of search engines", async () => {
    vi.stubEnv("NEXT_PUBLIC_SITE_URL", RENDER);
    expect(await robotsHeader()).toBe("noindex, nofollow");
    expect(robots().sitemap).toBeUndefined();
    // Search engines must be able to open the pages, or they never see the header.
    expect(robots().rules).toMatchObject({ allow: "/" });
  });

  it("leaves the real shop as it is", async () => {
    vi.stubEnv("NEXT_PUBLIC_SITE_URL", "https://avnnexora.com");
    expect(await robotsHeader()).toBeUndefined();
    expect(robots().sitemap).toBe("https://avnnexora.com/sitemap.xml");
  });

  it("shows the way to the real shop", () => {
    render(<TestSiteNotice />);
    expect(screen.getByRole("complementary", { name: "Test shop" })).toHaveTextContent("Nothing you order here is real.");
    expect(screen.getByRole("link", { name: "Go to avnnexora.com" })).toHaveAttribute("href", "https://avnnexora.com");
  });
});
