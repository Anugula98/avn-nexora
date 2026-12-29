"use client";

import { FallbackImage } from "@/components/media/FallbackImage";
import { cn } from "@/lib/utils";
import { photoOf } from "./mapProduct";
import { useProductChoice } from "./ProductChoice";
import { panelTitle } from "./ProductSections";

/**
 * The description, over a picture of the product in use when there is one: the picture that staff
 * gave the role "lifestyle", in the chosen colour.
 */
export function ProductDescription() {
  const { product, pictures } = useProductChoice();
  const picture = pictures.find((item) => item.role === "lifestyle");
  const photo = photoOf(picture);
  const paragraphs = (product.description ?? "").split(/\n\s*\n/).filter((text) => text.trim());
  return (
    <section
      aria-labelledby="description-title"
      className={cn("relative min-w-0 overflow-hidden", photo && "wide:min-h-[29.375rem] wide:bg-[#071425]")}
    >
      {photo && (
        <FallbackImage
          src={photo.src} srcSet={photo.srcSet} sizes="(max-width: 900px) 100vw, 770px" alt={picture?.alt_text || product.name}
          width={1400} height={860} loading="lazy" decoding="async"
          className="aspect-[14/10] h-auto w-full object-cover wide:absolute wide:inset-0 wide:aspect-auto wide:h-full"
        />
      )}
      <div className={cn(
        photo ? "relative px-5 py-6 wide:p-8" : "px-5 py-6 wide:px-7",
        // Over the picture the text is light in both themes: the shade behind it is always dark.
        photo && "wide:min-h-[29.375rem] wide:w-[47%] wide:bg-[linear-gradient(90deg,rgba(2,11,24,.94)_55%,rgba(2,11,24,0))] wide:pr-5 wide:text-[#f3f8ff]",
      )}>
        <h3 id="description-title" className={photo ? "mb-3.5 text-balance text-[1.875rem] font-bold leading-[1.12] tracking-[-0.02em]" : `${panelTitle} mb-3.5`}>
          {product.description_heading || "About this product"}
        </h3>
        <div className={cn("text-muted-foreground", photo ? "space-y-3.5 wide:text-[#d3e0f0]" : cn("[&>p]:mb-3.5 [&>p]:break-inside-avoid", paragraphs.length > 1 ? "gap-10 wide:columns-2" : "max-w-prose"))}>
          {paragraphs.map((text, index) => <p key={index} className="whitespace-pre-line text-pretty">{text}</p>)}
        </div>
      </div>
    </section>
  );
}
