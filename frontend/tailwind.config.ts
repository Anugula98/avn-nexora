import type { Config } from "tailwindcss";

/** A token from globals.css that also works with an opacity, such as bg-success/10. */
function token(name: string) {
  const color = ({ opacityValue }: { opacityValue?: string }) =>
    !opacityValue || opacityValue.startsWith("var(")
      ? `var(${name})`
      : `color-mix(in srgb, var(${name}) calc(${opacityValue} * 100%), transparent)`;
  return color as unknown as string; // Tailwind accepts a function here; its types do not say so.
}

const config: Config = {
  darkMode: ["class"],
  content: ["./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      // Below this width the shop is one column (globals.css uses the same number).
      screens: { wide: "901px" },
      colors: {
        background: token("--bg-primary"),
        foreground: token("--text-primary"),
        surface: token("--bg-surface"),
        border: token("--border-subtle"),
        input: token("--border-input"),
        graphite: { DEFAULT: token("--graphite"), foreground: token("--on-graphite") },
        primary: { DEFAULT: token("--accent-primary"), foreground: token("--accent-foreground") },
        muted: { DEFAULT: token("--bg-muted"), foreground: token("--text-muted") },
        field: token("--bg-field"),
        selected: token("--bg-selected"),
        violet: token("--violet"),
        success: { DEFAULT: token("--success"), foreground: token("--status-foreground") },
        warning: { DEFAULT: token("--warning"), foreground: token("--status-foreground") },
        danger: { DEFAULT: token("--danger"), foreground: token("--status-foreground") },
      },
      // Accent text is a little darker than the accent itself in the light theme, for contrast.
      textColor: { primary: { DEFAULT: token("--accent-text"), foreground: token("--accent-foreground") } },
      fontFamily: { display: "var(--font-display)" },
      // No text below 14px, whatever class a page uses.
      fontSize: { xs: ["0.875rem", { lineHeight: "1.25rem" }] },
      backgroundImage: { cart: "var(--cart-fill)", buy: "var(--buy-fill)", range: "var(--range-fill)" },
      // Fields 10px, buttons 12px, panels and pictures 16px.
      borderRadius: { button: "var(--radius-button)", DEFAULT: "var(--radius)", md: "var(--radius)", lg: "var(--radius-card)", xl: "var(--radius-image)" },
    },
  },
  plugins: [],
};

export default config;
