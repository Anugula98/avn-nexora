// Launch gate L-62: the shop's own server cuts every body it passes on to the API at a limit.
import { afterEach, describe, expect, it, vi } from "vitest";
import { apiRequest, TIMEOUT_ERROR_MESSAGE } from "@/services/api";
import { uploadPersonalisedReference } from "@/services/personalised";
import { uploadFileToSignedUrl } from "@/services/printing";
import { mockApi } from "@/test/mockApi";
import nextConfig from "../../next.config";

const MB = 1024 * 1024;

afterEach(() => vi.unstubAllGlobals());

describe("large uploads", () => {
  it("sends a 3D file straight to the API host, without the shop's cookies", async () => {
    const fetchMock = vi.fn(async () => new Response("{}", { status: 200 }));
    vi.stubGlobal("fetch", fetchMock);
    const target = "https://api.example.com/api/v1/printing/files/f-1/direct-upload/?token=t";
    const file = new File(["solid x"], "bracket.stl", { type: "model/stl" });

    await uploadFileToSignedUrl(target, file);

    // The signed link is the only permission. Cookies would also need a CSRF token.
    expect(fetchMock).toHaveBeenCalledWith(
      target,
      expect.objectContaining({ method: "PUT", body: file, credentials: "omit" }),
    );
  });

  // Photos need the customer's sign-in, so they do go through the shop. 10 MB is what we promise for
  // one photo; the form around it needs a little more. Without a setting Next stops at 10 MB.
  it("lets a 10 MB photo with its form through the shop", () => {
    const limit = Number(nextConfig.experimental?.proxyClientMaxBodySize ?? 10 * MB);
    expect(limit).toBeGreaterThan(10 * MB + 64 * 1024);
    // Next holds a passing body in memory, and the shop has 512 MB.
    expect(limit).toBeLessThanOrEqual(16 * MB);
  });

  // 10 MB at 1 Mbit/s takes 80 seconds; ordinary calls give up after 30.
  it("gives a photo on a slow connection more than 30 seconds", async () => {
    vi.useFakeTimers();
    try {
      mockApi([{ method: "POST", path: "/returns/1/photos/", hang: true }]);
      const body = new FormData();
      body.set("file", new File(["x"], "photo.jpg"));
      const settled = vi.fn();
      const upload = apiRequest("/returns/1/photos/", { method: "POST", body }).catch(settled);
      await vi.advanceTimersByTimeAsync(90_000);
      expect(settled).not.toHaveBeenCalled();
      await vi.advanceTimersByTimeAsync(300_000); // but never for ever
      await upload;
      expect(settled).toHaveBeenCalledWith(expect.objectContaining({ message: TIMEOUT_ERROR_MESSAGE }));
    } finally {
      vi.useRealTimers();
    }
  });

  it("refuses a reference picture above 10 MB before sending it", async () => {
    const calls = mockApi([]);
    const photo = new File([new Uint8Array(10 * MB + 1)], "photo.jpg", { type: "image/jpeg" });
    await expect(uploadPersonalisedReference("o-1", photo, "customer_photo")).rejects.toThrow(/10 MB/);
    expect(calls).toEqual([]);
  });
});
