"use client";

import { useCallback, useEffect, useRef, useState, type ReactNode } from "react";
import { FallbackImage } from "@/components/media/FallbackImage";
import { icons } from "@/components/ui/icons";
import { useInView } from "@/hooks/useInView";
import { useReducedMotion } from "@/hooks/useReducedMotion";
import { staysDark, type Banner } from "@/services/banners";
import { SiteLink } from "./SiteLink";
import "./banners.css";

const SECONDS = 6.5;

/** Draws a "Live 3D printer" banner. `layout` puts the picture and the controls in their places. */
export type RenderPrinter = (options: {
  banner: Banner;
  active: boolean;
  layout: (picture: ReactNode, controls: ReactNode) => ReactNode;
}) => ReactNode;

function Picture({ banner, first }: { banner: Banner; first: boolean }) {
  const { image } = banner;
  if (!image) return null;
  const light = staysDark(banner) ? null : image.light;
  // CSS shows the one of the theme. "lazy" keeps the browser from downloading the other one; only the
  // first dark picture loads at once, because dark is the standard theme.
  return [{ of: image, on: light ? "bn-on-dark" : undefined }, { of: light, on: "bn-on-light" }].map(({ of, on }) => of && (
    <picture key={of.src} className={on}>
      {/* Phones only: on a tablet the tall picture would lose its lower half. */}
      {of.mobileSrcset && <source media="(max-width: 620px)" srcSet={of.mobileSrcset} sizes="100vw" />}
      <FallbackImage
        className="bn-media" src={of.src} srcSet={of.srcset} alt={image.alt} width={1920} height={760}
        // On phones the wide picture is cropped to its height, so it is drawn wider than the screen.
        sizes="(max-width: 900px) 220vw, 100vw"
        loading={first && of === image ? "eager" : "lazy"} fetchPriority={first ? "high" : undefined} decoding="async"
      />
    </picture>
  ));
}

function Video({ banner, first, playing }: { banner: Banner; first: boolean; playing: boolean }) {
  const video = useRef<HTMLVideoElement>(null);
  const [failed, setFailed] = useState(false);
  useEffect(() => {
    if (playing) video.current?.play()?.catch(() => {}); // The browser may refuse: the still picture stays.
    else video.current?.pause();
  }, [playing]);
  return (
    <>
      <Picture banner={banner} first={first} />
      {!failed && (
        <video
          ref={video} className="bn-media" src={banner.video} muted loop playsInline preload="none"
          aria-hidden="true" onError={() => setFailed(true)}
        />
      )}
    </>
  );
}

function Slide({ banner, controls }: { banner: Banner; controls?: ReactNode }) {
  return (
    <>
      <div className="bn-shade" aria-hidden="true" />
      <div className="store-width bn-body">
        <div className="bn-text">
          <h2>{banner.title}</h2>
          {banner.text && <p>{banner.text}</p>}
          {banner.buttons.length > 0 && (
            <div className="bn-buttons">
              {banner.buttons.map(({ text, link }, index) => (
                <SiteLink key={index} href={link} className={index ? "bn-button bn-button-2" : "bn-button"}>{text}</SiteLink>
              ))}
            </div>
          )}
          {controls}
        </div>
      </div>
    </>
  );
}

/** The large banners. They move by themselves until the visitor points at them, tabs in or pauses. */
export function BannerCarousel({ banners, renderPrinter, label = "Banners" }: {
  banners: Banner[];
  renderPrinter: RenderPrinter;
  label?: string;
}) {
  const section = useRef<HTMLElement>(null);
  const rail = useRef<HTMLDivElement>(null);
  const settle = useRef<number | undefined>(undefined);
  const current = useRef(0);
  const [index, setIndex] = useState(0);
  const [playing, setPlaying] = useState(true);
  const [pointed, setPointed] = useState(false);
  const [focused, setFocused] = useState(false);
  const calm = useReducedMotion();
  const inView = useInView(section); // Also false while the browser tab is hidden.
  const count = banners.length;
  const moves = count > 1 && !calm;
  const running = moves && playing && inView && !pointed && !focused;
  const hasVideo = !calm && banners.some((banner) => banner.media === "video" && banner.video);

  const show = useCallback((to: number) => {
    current.current = to;
    setIndex(to);
  }, []);
  const go = useCallback((to: number) => {
    const next = (to + count) % count;
    show(next);
    const element = rail.current;
    element?.scrollTo?.({ left: next * element.clientWidth, behavior: calm ? "auto" : "smooth" });
  }, [count, calm, show]);

  // A swipe moves the rail itself. Follow it once it has settled.
  function onScroll() {
    window.clearTimeout(settle.current);
    settle.current = window.setTimeout(() => {
      const element = rail.current;
      if (element?.clientWidth) show(Math.min(count - 1, Math.round(element.scrollLeft / element.clientWidth)));
    }, 140);
  }
  useEffect(() => () => window.clearTimeout(settle.current), []);

  // Keep the same banner in view when the window changes size.
  useEffect(() => {
    const element = rail.current;
    if (!element || typeof ResizeObserver === "undefined") return;
    const observer = new ResizeObserver(() => { element.scrollLeft = current.current * element.clientWidth; });
    observer.observe(element);
    return () => observer.disconnect();
  }, []);

  const PlayIcon = playing ? icons.pause : icons.play;
  return (
    <section
      ref={section} className="bn" aria-roledescription="carousel" aria-label={label}
      // A tap also "enters" on a phone and would hold the banners for good, so only a mouse counts.
      onPointerEnter={(event) => { if (event.pointerType === "mouse") setPointed(true); }}
      onPointerLeave={() => setPointed(false)}
      onFocus={(event) => { if (event.target.matches(":focus-visible")) setFocused(true); }}
      onBlur={(event) => { if (!event.currentTarget.contains(event.relatedTarget)) setFocused(false); }}
    >
      <div className="bn-rail" ref={rail} onScroll={onScroll}>
        {banners.map((banner, at) => {
          const active = at === index;
          const first = at === 0;
          return (
            <div
              key={banner.id} className={staysDark(banner) ? "bn-slide dark" : "bn-slide"} role="group" aria-roledescription="slide" inert={!active}
              data-printer={banner.media === "printer" || undefined}
              aria-label={`${at + 1} of ${count}: ${banner.name}`}
            >
              {banner.media === "printer" ? renderPrinter({
                banner, active,
                layout: (picture, controls) => <>{picture}<Slide banner={banner} controls={controls} /></>,
              }) : (
                <>
                  {banner.media === "video" && banner.video && !calm
                    ? <Video banner={banner} first={first} playing={active && playing && inView} />
                    : <Picture banner={banner} first={first} />}
                  <Slide banner={banner} />
                </>
              )}
            </div>
          );
        })}
      </div>
      {(count > 1 || hasVideo) && (
        <div
          className={`store-width bn-controls${banners[index] && staysDark(banners[index]) ? " dark" : ""}`}
          data-alone={count === 1 || undefined}>
          {(moves || hasVideo) && (
            <button
              type="button" className="bn-round" aria-label={playing ? "Pause banners" : "Play banners"}
              onClick={() => setPlaying(!playing)}
            >
              <PlayIcon size={18} fill="currentColor" aria-hidden="true" />
            </button>
          )}
          {count > 1 && (
            <>
              <div className="bn-tabs">
                {banners.map((banner, at) => (
                  <button
                    key={banner.id} type="button" aria-label={`Show banner: ${banner.name}`}
                    aria-current={at === index} onClick={() => go(at)}
                  >
                    <span className="bn-name">{banner.name}</span>
                    <span className="bn-track">
                      {at === index && (
                        // The bar is also the clock: when it is full, the next banner comes.
                        <span
                          key={`${index}-${playing}`} data-moves={(moves && playing) || undefined}
                          style={{
                            animationDuration: `${SECONDS}s`, animationPlayState: running ? "running" : "paused",
                          }}
                          onAnimationEnd={() => go(index + 1)}
                        />
                      )}
                    </span>
                  </button>
                ))}
              </div>
              <button type="button" className="bn-round bn-arrow" aria-label="Previous banner" onClick={() => go(index - 1)}>
                <icons.left size={20} aria-hidden="true" />
              </button>
              <button type="button" className="bn-round bn-arrow" aria-label="Next banner" onClick={() => go(index + 1)}>
                <icons.right size={20} aria-hidden="true" />
              </button>
            </>
          )}
        </div>
      )}
    </section>
  );
}
