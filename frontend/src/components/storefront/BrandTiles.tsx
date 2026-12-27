import Link from "next/link";
import type { StorefrontLink } from "@/services/storefront";

/** The brands on sale: a logo where Django admin has one, else the name. */
export function BrandTiles({ brands }: { brands: StorefrontLink[] }) {
  return (
    <ul className="brand-tiles">
      {brands.map((brand) => (
        <li key={brand.href}>
          <Link href={brand.href} className="pg-box pg-lift">
            {brand.image_url
              // eslint-disable-next-line @next/next/no-img-element -- already resized by Cloudinary
              ? <img src={brand.image_url} alt={brand.label} loading="lazy" />
              : <strong className="font-display text-xl font-bold">{brand.label}</strong>}
          </Link>
        </li>
      ))}
    </ul>
  );
}
