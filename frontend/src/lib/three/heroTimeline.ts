export const BUILD_SECONDS = 16;
export const HOLD_SECONDS = 3.5;
export const FADE_SECONDS = 1;
const LOOP_SECONDS = BUILD_SECONDS + HOLD_SECONDS + FADE_SECONDS;

/** State of the build, hold, fade loop. `progress` is the printed share of the part, 0 to 1. */
export function heroTimeline(seconds: number): {
  progress: number;
  opacity: number;
  printing: boolean;
} {
  const time = ((seconds % LOOP_SECONDS) + LOOP_SECONDS) % LOOP_SECONDS;
  if (time < BUILD_SECONDS) return { progress: time / BUILD_SECONDS, opacity: 1, printing: true };
  const fade = time - BUILD_SECONDS - HOLD_SECONDS;
  return { progress: 1, opacity: fade > 0 ? 1 - fade / FADE_SECONDS : 1, printing: false };
}
