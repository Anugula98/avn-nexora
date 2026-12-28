"use client";

import { FallbackImage } from "@/components/media/FallbackImage";
import { staysDark, type Banner } from "@/services/banners";
import { useRail } from "./Rail";
import { SiteLink } from "./SiteLink";
import "./banners.css";

/** The small banners. They move only when the visitor moves them. */
export function PromoRail({ banners, label = "Offers and services" }: { banners: Banner[]; label?: string }) {
  const { list, onScroll, arrows } = useRail("offers");
  return (
    <section className="store-width h3d-section" aria-label={label}>
      <ul className="bn-promos" ref={list} onScroll={onScroll}>
        {banners.map((banner) => {
          const button = banner.buttons[0];
          const light = staysDark(banner) ? null : banner.image?.light;
          const content = (
            <>
              {[{ of: banner.image, on: light ? "bn-on-dark" : undefined }, { of: light, on: "bn-on-light" }].map(({ of, on }) => of && (
                <FallbackImage
                  key={of.src} className={on} src={of.src} srcSet={of.srcset} alt={banner.image!.alt}
                  sizes="(max-width: 900px) 220vw, 960px" loading="lazy" decoding="async"
                />
              ))}
              <span className="bn-shade" aria-hidden="true" />
              <span className="bn-promo-text">
                <strong>{banner.title}</strong>
                {banner.text && <span>{banner.text}</span>}
                {button && <em>{button.text}</em>}
              </span>
            </>
          );
          return (
            <li key={banner.id} className={staysDark(banner) ? "dark" : undefined}>
              {button
                ? <SiteLink className="bn-promo" href={button.link}>{content}</SiteLink>
                : <div className="bn-promo">{content}</div>}
            </li>
          );
        })}
      </ul>
      {arrows}
    </section>
  );
}
