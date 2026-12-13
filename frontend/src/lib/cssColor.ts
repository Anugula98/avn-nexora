/** Current value of a design-system colour variable, for canvases that CSS cannot style. */
export function cssColor(name: `--${string}`): string {
  return getComputedStyle(document.documentElement).getPropertyValue(name).trim();
}
