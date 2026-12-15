// Canvas textures need the fonts loaded first; CSS alone loads them too late.
export const fontsReady = Promise.all(
  ['700 40px "Space Grotesk Variable"', '600 40px "Inter Variable"'].map((f) => document.fonts.load(f)),
).catch(() => {});
