/**
 * OptimizedImage Component
 *
 * A production-ready React component for rendering optimized images from Cloudinary.
 * Provides:
 * - Responsive images with srcset
 * - Automatic WebP/AVIF delivery
 * - Lazy loading
 * - Fallback images
 * - Error handling
 * - Accessibility (alt text, role)
 * - Loading states (blur-up placeholder)
 *
 * Usage:
 * <OptimizedImage
 *   src="https://res.cloudinary.com/..."
 *   alt="Product image"
 *   width={400}
 *   height={300}
 *   priority={false}
 * />
 */

import { CSSProperties, ImgHTMLAttributes, useEffect, useState } from "react";

export interface OptimizedImageProps extends Omit<ImgHTMLAttributes<HTMLImageElement>, "ref"> {
  /** Full Cloudinary secure URL (https://res.cloudinary.com/...) */
  src: string;
  /** Alt text for accessibility */
  alt: string;
  /** Display width in CSS pixels */
  width?: number;
  /** Display height in CSS pixels */
  height?: number;
  /** Render as next/image (server-side optimization) if available */
  priority?: boolean;
  /** Enable lazy loading (default: true) */
  lazy?: boolean;
  /** Fallback image URL if main image fails */
  fallback?: string;
  /** Additional CSS classes */
  className?: string;
  /** Additional inline styles */
  style?: CSSProperties;
  /** Responsive widths for srcset (default: [300, 600, 1200]) */
  widths?: number[];
  /** Object-fit CSS property (default: 'cover') */
  objectFit?: "cover" | "contain" | "fill" | "scale-down";
  /** Object-position CSS property (default: 'center') */
  objectPosition?: string;
  /** Show loading skeleton while image loads */
  showSkeleton?: boolean;
  /** Callback when image successfully loads */
  onLoad?: () => void;
  /** Callback when image fails to load */
  onError?: () => void;
}

/**
 * Validate that URL is a proper Cloudinary secure delivery URL
 */
function isValidCloudinaryUrl(url: string): boolean {
  if (!url || typeof url !== "string") return false;
  try {
    const urlObj = new URL(url);
    return (
      urlObj.protocol === "https:" &&
      urlObj.hostname === "res.cloudinary.com" &&
      urlObj.pathname.includes("/image/upload/")
    );
  } catch {
    return false;
  }
}

/**
 * Generate srcset for responsive image loading
 * Modifies Cloudinary URL to include responsive widths
 */
function generateSrcSet(url: string, widths: number[]): string {
  if (!isValidCloudinaryUrl(url)) return "";

  return widths
    .map((width) => {
      // Insert width transformation before filename
      // Format: .../upload/ -> .../upload/f_auto,q_auto,w_SIZE/
      const srcsetUrl = url.replace(
        /\/image\/upload\//,
        `/image/upload/f_auto,q_auto,w_${width}/`
      );
      return `${srcsetUrl} ${width}w`;
    })
    .join(", ");
}

/**
 * OptimizedImage Component
 *
 * Renders an optimized Cloudinary image with responsive sizing,
 * lazy loading, error handling, and fallback support.
 */
export function OptimizedImage({
  src,
  alt,
  width,
  height,
  priority = false,
  lazy = true,
  fallback,
  className = "",
  style: styleOverride,
  widths = [300, 600, 1200],
  objectFit = "cover",
  objectPosition = "center",
  showSkeleton = false,
  onLoad: onLoadCallback,
  onError: onErrorCallback,
  ...imgProps
}: OptimizedImageProps) {
  const isValid = isValidCloudinaryUrl(src);
  const [loadedSrc, setLoadedSrc] = useState<string | null>(null);
  const [failedSrc, setFailedSrc] = useState<string | null>(null);
  const [fallbackFailedSrc, setFallbackFailedSrc] = useState<string | null>(null);

  useEffect(() => {
    if (!isValid) {
      console.warn(`Invalid Cloudinary URL: ${src}`);
    }
  }, [isValid, src]);

  const isLoaded = loadedSrc === src;
  const usingFallback = Boolean(fallback) && (!isValid || failedSrc === src);
  const currentSrc = usingFallback && fallback ? fallback : src;
  const hasFailed = usingFallback ? fallbackFailedSrc === currentSrc : failedSrc === src;

  const handleLoad = () => {
    setLoadedSrc(src);
    onLoadCallback?.();
  };

  const handleError = () => {
    console.error(`Failed to load image: ${currentSrc}`);
    if (!usingFallback && fallback) {
      setFailedSrc(src);
    } else if (usingFallback) {
      setFallbackFailedSrc(currentSrc);
      onErrorCallback?.();
    } else {
      setFailedSrc(src);
      onErrorCallback?.();
    }
  };

  // Build srcset only for valid Cloudinary URLs
  const srcSet =
    !hasFailed && isValidCloudinaryUrl(currentSrc)
      ? generateSrcSet(currentSrc, widths)
      : undefined;

  // Responsive sizes descriptor
  const sizes = width
    ? `(max-width: 640px) 100vw, (max-width: 1024px) 50vw, ${width}px`
    : "(max-width: 640px) 100vw, (max-width: 1024px) 50vw, 100vw";

  const style: CSSProperties = {
    width: width ? `${width}px` : "100%",
    height: height ? `${height}px` : "auto",
    aspectRatio:
      width && height
        ? `${width} / ${height}`
        : width
          ? "auto"
          : undefined,
    objectFit,
    objectPosition,
    opacity: isLoaded ? 1 : 0.5,
    transition: "opacity 200ms ease-in-out",
    ...styleOverride,
  };

  return (
    <div
      style={{
        position: "relative",
        width: width ? `${width}px` : "100%",
        height: height ? `${height}px` : "auto",
        overflow: "hidden",
        backgroundColor: showSkeleton && !isLoaded ? "#f0f0f0" : "transparent",
      }}
    >
      {/* Loading skeleton/placeholder */}
      {showSkeleton && !isLoaded && (
        <div
          style={{
            position: "absolute",
            inset: 0,
            backgroundColor: "#f0f0f0",
            animation: "pulse 2s cubic-bezier(0.4, 0, 0.6, 1) infinite",
            zIndex: 1,
          }}
          aria-hidden="true"
        />
      )}

      {/* Actual image */}
      {!(hasFailed && !fallback) && (
        // eslint-disable-next-line @next/next/no-img-element
        <img
          src={currentSrc}
          alt={alt}
          srcSet={srcSet}
          sizes={sizes}
          className={className}
          style={style}
          loading={lazy && !priority ? "lazy" : "eager"}
          decoding={priority ? "sync" : "async"}
          onLoad={handleLoad}
          onError={handleError}
          {...imgProps}
        />
      )}

      {/* Error state - show fallback or placeholder */}
      {hasFailed && !fallback && (
        <div
          style={{
            position: "absolute",
            inset: 0,
            display: "flex",
            alignItems: "center",
            justifyContent: "center",
            backgroundColor: "#e5e5e5",
            color: "#666",
            fontSize: "12px",
            textAlign: "center",
            padding: "8px",
          }}
          role="img"
          aria-label={alt}
        >
          <span>Image failed to load</span>
        </div>
      )}

      <style>{`
        @keyframes pulse {
          0%, 100% {
            opacity: 1;
          }
          50% {
            opacity: 0.5;
          }
        }
      `}</style>
    </div>
  );
}

/**
 * PictureImage Component
 *
 * Advanced component using <picture> element for more control over format selection.
 * Provides explicit WebP/AVIF fallback chain.
 */
export interface PictureImageProps extends Omit<OptimizedImageProps, "srcSet"> {
  /** Use picture element for format control */
  usePicture?: boolean;
}

export function PictureImage({
  src,
  alt,
  width,
  height,
  priority = false,
  lazy = true,
  fallback,
  className = "",
  style: styleOverride,
  widths = [300, 600, 1200],
  objectFit = "cover",
  objectPosition = "center",
  usePicture = false,
  ...props
}: PictureImageProps) {
  if (!usePicture) {
    return (
      <OptimizedImage
        src={src}
        alt={alt}
        width={width}
        height={height}
        priority={priority}
        lazy={lazy}
        fallback={fallback}
        className={className}
        style={styleOverride}
        widths={widths}
        objectFit={objectFit}
        objectPosition={objectPosition}
        {...props}
      />
    );
  }

  if (!isValidCloudinaryUrl(src)) {
    return (
      // eslint-disable-next-line @next/next/no-img-element
      <img
        src={fallback || src}
        alt={alt}
        style={{
          width: width ? `${width}px` : "100%",
          height: height ? `${height}px` : "auto",
          ...styleOverride,
        }}
        className={className}
      />
    );
  }

  // Build srcset variants for each format
  const avifSrcSet = generateSrcSet(src.replace("/upload/", "/upload/f_avif,q_auto/"), widths);
  const webpSrcSet = generateSrcSet(src.replace("/upload/", "/upload/f_webp,q_auto/"), widths);
  const jpegSrcSet = generateSrcSet(src.replace("/upload/", "/upload/f_jpeg,q_auto/"), widths);

  const sizes = width
    ? `(max-width: 640px) 100vw, (max-width: 1024px) 50vw, ${width}px`
    : "(max-width: 640px) 100vw, (max-width: 1024px) 50vw, 100vw";

  const style: CSSProperties = {
    width: width ? `${width}px` : "100%",
    height: height ? `${height}px` : "auto",
    objectFit,
    objectPosition,
    ...styleOverride,
  };

  return (
    <picture>
      {/* AVIF - best compression */}
      <source srcSet={avifSrcSet} sizes={sizes} type="image/avif" />

      {/* WebP - good compression, good browser support */}
      <source srcSet={webpSrcSet} sizes={sizes} type="image/webp" />

      {/* JPEG - fallback for all browsers */}
      <source srcSet={jpegSrcSet} sizes={sizes} type="image/jpeg" />

      {/* Final fallback image */}
      <img
        src={src}
        alt={alt}
        sizes={sizes}
        style={style}
        loading={lazy ? "lazy" : "eager"}
        decoding={priority ? "sync" : "async"}
        className={className}
        {...props}
      />
    </picture>
  );
}

export default OptimizedImage;
