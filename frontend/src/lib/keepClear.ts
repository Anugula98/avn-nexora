/**
 * Ref for controls the floating WhatsApp button must not cover on a phone. While they are in the
 * lowest quarter of the screen, where the button floats, <body> carries `data-buying` (globals.css).
 */
export function keepClear(element: HTMLElement | null) {
  if (!element || typeof IntersectionObserver === "undefined") return;
  const observer = new IntersectionObserver((entries) => {
    document.body.toggleAttribute("data-buying", entries[entries.length - 1].isIntersecting);
  }, { rootMargin: "-75% 0px 0px 0px" });
  observer.observe(element);
  return () => {
    observer.disconnect();
    document.body.removeAttribute("data-buying");
  };
}
