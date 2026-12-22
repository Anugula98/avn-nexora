/**
 * OptimizedImage Component Tests
 *
 * Tests for Cloudinary image optimization:
 * - Valid/invalid URL validation
 * - Responsive srcset generation
 * - Fallback image handling
 * - Error states and callbacks
 * - Lazy loading behavior
 * - Accessibility attributes
 */

import React from "react";
import { describe, it, expect, vi } from "vitest";
import { render, screen, waitFor } from "@testing-library/react";
import "@testing-library/jest-dom";
import { OptimizedImage, PictureImage } from "./OptimizedImage";

describe("OptimizedImage Component", () => {
  const validCloudinaryUrl =
    "https://res.cloudinary.com/demo/image/upload/v1234567890/sample.jpg";
  const fallbackUrl = "https://example.com/fallback.jpg";

  describe("URL Validation", () => {
    it("renders with valid Cloudinary URL", () => {
      render(
        <OptimizedImage src={validCloudinaryUrl} alt="Test image" />
      );
      const img = screen.getByAltText("Test image") as HTMLImageElement;
      expect(img).toBeInTheDocument();
      expect(img.src).toBe(validCloudinaryUrl);
    });

    it("warns and uses fallback for invalid Cloudinary URL", () => {
      const consoleWarn = vi.spyOn(console, "warn").mockImplementation(() => {});
      render(
        <OptimizedImage
          src="https://asset.cloudinary.com/invalid"
          alt="Test image"
          fallback={fallbackUrl}
        />
      );
      expect(consoleWarn).toHaveBeenCalledWith(
        expect.stringContaining("Invalid Cloudinary URL")
      );
      consoleWarn.mockRestore();
    });

    it("validates protocol (must be https)", () => {
      const consoleWarn = vi.spyOn(console, "warn").mockImplementation(() => {});
      render(
        <OptimizedImage
          src="http://res.cloudinary.com/demo/image/upload/sample.jpg"
          alt="Test image"
        />
      );
      expect(consoleWarn).toHaveBeenCalled();
      consoleWarn.mockRestore();
    });

    it("validates hostname (must be res.cloudinary.com)", () => {
      const consoleWarn = vi.spyOn(console, "warn").mockImplementation(() => {});
      render(
        <OptimizedImage
          src="https://assets.cloudinary.com/demo/image/upload/sample.jpg"
          alt="Test image"
        />
      );
      expect(consoleWarn).toHaveBeenCalled();
      consoleWarn.mockRestore();
    });

    it("validates upload path (must contain /image/upload/)", () => {
      const consoleWarn = vi.spyOn(console, "warn").mockImplementation(() => {});
      render(
        <OptimizedImage
          src="https://res.cloudinary.com/demo/raw/upload/sample.txt"
          alt="Test image"
        />
      );
      expect(consoleWarn).toHaveBeenCalled();
      consoleWarn.mockRestore();
    });
  });

  describe("Responsive Sizing", () => {
    it("generates srcset with default widths", () => {
      render(
        <OptimizedImage src={validCloudinaryUrl} alt="Test image" />
      );
      const img = screen.getByAltText("Test image") as HTMLImageElement;
      const srcset = img.srcset;
      expect(srcset).toContain("w_300");
      expect(srcset).toContain("w_600");
      expect(srcset).toContain("w_1200");
    });

    it("generates srcset with custom widths", () => {
      render(
        <OptimizedImage
          src={validCloudinaryUrl}
          alt="Test image"
          widths={[400, 800]}
        />
      );
      const img = screen.getByAltText("Test image") as HTMLImageElement;
      expect(img.srcset).toContain("w_400");
      expect(img.srcset).toContain("w_800");
      expect(img.srcset).not.toContain("w_300");
    });

    it("adds f_auto and q_auto to srcset", () => {
      render(
        <OptimizedImage src={validCloudinaryUrl} alt="Test image" />
      );
      const img = screen.getByAltText("Test image") as HTMLImageElement;
      expect(img.srcset).toContain("f_auto");
      expect(img.srcset).toContain("q_auto");
    });

    it("sets correct sizes attribute", () => {
      render(
        <OptimizedImage src={validCloudinaryUrl} alt="Test image" width={400} />
      );
      const img = screen.getByAltText("Test image") as HTMLImageElement;
      expect(img.sizes).toContain("400px");
      expect(img.sizes).toContain("100vw");
    });

    it("respects aspect ratio when width and height provided", () => {
      render(
        <OptimizedImage
          src={validCloudinaryUrl}
          alt="Test image"
          width={400}
          height={300}
        />
      );
      const img = screen.getByAltText("Test image");
      expect(img).toHaveStyle({
        aspectRatio: "400 / 300",
      });
    });
  });

  describe("Lazy Loading", () => {
    it("sets lazy loading by default", () => {
      render(
        <OptimizedImage src={validCloudinaryUrl} alt="Test image" />
      );
      const img = screen.getByAltText("Test image") as HTMLImageElement;
      expect(img).toHaveAttribute("loading", "lazy");
    });

    it("disables lazy loading when priority is true", () => {
      render(
        <OptimizedImage src={validCloudinaryUrl} alt="Test image" priority />
      );
      const img = screen.getByAltText("Test image") as HTMLImageElement;
      expect(img).toHaveAttribute("loading", "eager");
    });

    it("disables lazy loading when lazy is false", () => {
      render(
        <OptimizedImage src={validCloudinaryUrl} alt="Test image" lazy={false} />
      );
      const img = screen.getByAltText("Test image") as HTMLImageElement;
      expect(img).toHaveAttribute("loading", "eager");
    });

    it("sets sync decoding for priority images", () => {
      render(
        <OptimizedImage src={validCloudinaryUrl} alt="Test image" priority />
      );
      const img = screen.getByAltText("Test image") as HTMLImageElement;
      expect(img).toHaveAttribute("decoding", "sync");
    });

    it("sets async decoding for lazy images", () => {
      render(
        <OptimizedImage src={validCloudinaryUrl} alt="Test image" />
      );
      const img = screen.getByAltText("Test image") as HTMLImageElement;
      expect(img).toHaveAttribute("decoding", "async");
    });
  });

  describe("Error Handling", () => {
    it("calls onError callback when image fails to load", async () => {
      const onError = vi.fn();
      render(
        <OptimizedImage src={validCloudinaryUrl} alt="Test image" onError={onError} />
      );
      const img = screen.getByAltText("Test image") as HTMLImageElement;
      img.dispatchEvent(new Event("error"));
      await waitFor(() => {
        expect(onError).toHaveBeenCalled();
      });
    });

    it("attempts fallback image when primary fails", async () => {
      render(
        <OptimizedImage
          src={validCloudinaryUrl}
          alt="Test image"
          fallback={fallbackUrl}
        />
      );
      const img = screen.getByAltText("Test image") as HTMLImageElement;
      const originalSrc = img.src;
      img.dispatchEvent(new Event("error"));
      await waitFor(() => {
        expect(img.src).not.toBe(originalSrc);
      });
    });

    it("shows error placeholder when no fallback provided", async () => {
      render(
        <OptimizedImage src={validCloudinaryUrl} alt="Test image" />
      );
      const img = screen.getByAltText("Test image") as HTMLImageElement;
      img.dispatchEvent(new Event("error"));
      await waitFor(() => {
        expect(screen.getByText("Image failed to load")).toBeInTheDocument();
      });
    });

    it("calls onLoad callback when image loads successfully", async () => {
      const onLoad = vi.fn();
      render(
        <OptimizedImage src={validCloudinaryUrl} alt="Test image" onLoad={onLoad} />
      );
      const img = screen.getByAltText("Test image") as HTMLImageElement;
      img.dispatchEvent(new Event("load"));
      await waitFor(() => {
        expect(onLoad).toHaveBeenCalled();
      });
    });

    it("updates opacity when image loads", async () => {
      render(
        <OptimizedImage src={validCloudinaryUrl} alt="Test image" />
      );
      const img = screen.getByAltText("Test image") as HTMLImageElement;
      expect(img).toHaveStyle({ opacity: "0.5" });
      img.dispatchEvent(new Event("load"));
      await waitFor(() => {
        expect(img).toHaveStyle({ opacity: "1" });
      });
    });
  });

  describe("Accessibility", () => {
    it("renders with alt text", () => {
      render(
        <OptimizedImage src={validCloudinaryUrl} alt="Product image" />
      );
      expect(screen.getByAltText("Product image")).toBeInTheDocument();
    });

    it("sets aria-label on error placeholder", async () => {
      render(
        <OptimizedImage src={validCloudinaryUrl} alt="Product image" />
      );
      const img = screen.getByAltText("Product image") as HTMLImageElement;
      img.dispatchEvent(new Event("error"));
      await waitFor(() => {
        const errorDiv = screen.getByRole("img", { hidden: false });
        expect(errorDiv).toHaveAttribute("aria-label", "Product image");
      });
    });
  });

  describe("Styling", () => {
    it("applies width and height dimensions", () => {
      render(
        <OptimizedImage
          src={validCloudinaryUrl}
          alt="Test image"
          width={300}
          height={200}
        />
      );
      const img = screen.getByAltText("Test image") as HTMLImageElement;
      expect(img.style.width).toBe("300px");
      expect(img.style.height).toBe("200px");
    });

    it("applies object-fit and object-position", () => {
      // A valid CSS value: like browsers, jsdom drops invalid ones such as "top-left".
      render(
        <OptimizedImage
          src={validCloudinaryUrl}
          alt="Test image"
          objectFit="contain"
          objectPosition="left top"
        />
      );
      const img = screen.getByAltText("Test image") as HTMLImageElement;
      expect(img.style.objectFit).toBe("contain");
      expect(img.style.objectPosition).toBe("left top");
    });

    it("merges custom styles with defaults", () => {
      render(
        <OptimizedImage
          src={validCloudinaryUrl}
          alt="Test image"
          style={{ border: "1px solid red" }}
        />
      );
      const img = screen.getByAltText("Test image") as HTMLImageElement;
      expect(img.style.border).toBe("1px solid red");
    });

    it("applies custom className", () => {
      render(
        <OptimizedImage
          src={validCloudinaryUrl}
          alt="Test image"
          className="custom-image"
        />
      );
      const img = screen.getByAltText("Test image") as HTMLImageElement;
      expect(img).toHaveClass("custom-image");
    });
  });

  describe("Loading Skeleton", () => {
    it("shows skeleton while loading when showSkeleton is true", () => {
      const { container } = render(
        <OptimizedImage
          src={validCloudinaryUrl}
          alt="Test image"
          showSkeleton
        />
      );
      const skeleton =
        container.querySelector('[style*="f0f0f0"]') ||
        container.querySelector('[style*="240, 240, 240"]');
      expect(skeleton).toBeInTheDocument();
    });

    it("hides skeleton after image loads", async () => {
      const { container } = render(
        <OptimizedImage
          src={validCloudinaryUrl}
          alt="Test image"
          showSkeleton
        />
      );
      let skeleton =
        container.querySelector('[style*="f0f0f0"]') ||
        container.querySelector('[style*="240, 240, 240"]');
      expect(skeleton).toBeInTheDocument();

      const img = screen.getByAltText("Test image") as HTMLImageElement;
      img.dispatchEvent(new Event("load"));

      await waitFor(() => {
        skeleton = container.querySelector('[style*="f0f0f0"]');
        expect(skeleton).not.toBeInTheDocument();
      });
    });
  });
});

describe("PictureImage Component", () => {
  const validCloudinaryUrl =
    "https://res.cloudinary.com/demo/image/upload/v1234567890/sample.jpg";

  it("renders OptimizedImage when usePicture is false", () => {
    render(
      <PictureImage src={validCloudinaryUrl} alt="Test image" usePicture={false} />
    );
    expect(screen.getByAltText("Test image")).toBeInTheDocument();
  });

  it("renders picture element when usePicture is true", () => {
    const { container } = render(
      <PictureImage src={validCloudinaryUrl} alt="Test image" usePicture />
    );
    expect(container.querySelector("picture")).toBeInTheDocument();
  });

  it("generates AVIF, WebP, and JPEG sources in correct order", () => {
    const { container } = render(
      <PictureImage src={validCloudinaryUrl} alt="Test image" usePicture />
    );
    const sources = container.querySelectorAll("picture source");
    expect(sources[0]).toHaveAttribute("type", "image/avif");
    expect(sources[1]).toHaveAttribute("type", "image/webp");
    expect(sources[2]).toHaveAttribute("type", "image/jpeg");
  });

  it("includes format transformations in srcset", () => {
    const { container } = render(
      <PictureImage src={validCloudinaryUrl} alt="Test image" usePicture />
    );
    const avifSource = container.querySelectorAll("picture source")[0];
    expect(avifSource.getAttribute("srcset")).toContain("f_avif");
    const webpSource = container.querySelectorAll("picture source")[1];
    expect(webpSource.getAttribute("srcset")).toContain("f_webp");
  });
});
