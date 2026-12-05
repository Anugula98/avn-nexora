import type { Config } from "tailwindcss";

const config: Config = {
  darkMode: ["class"],
  content: ["./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        background: "var(--bg-primary)",
        foreground: "var(--text-primary)",
        surface: "var(--bg-surface)",
        border: "var(--border-subtle)",
        graphite: "#121316",
        silver: "#C0C5CE",
        cyan: {
          electric: "#00E5FF",
          accessible: "#0E7490",
        },
        neutral: {
          white: "#FAFAFA",
        },
        primary: {
          DEFAULT: "var(--accent-primary)",
          foreground: "var(--accent-foreground)",
        },
        muted: {
          DEFAULT: "var(--bg-muted)",
          foreground: "var(--text-muted)",
        },
      },
    },
  },
  plugins: [],
};

export default config;
