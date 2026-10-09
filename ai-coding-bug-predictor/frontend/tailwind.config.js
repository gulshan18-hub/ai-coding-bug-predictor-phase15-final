/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,ts,jsx,tsx}"],
  theme: {
    extend: {
      colors: {
        ink: "var(--color-ink)",
        "ink-muted": "var(--color-ink-muted)",
        bg: "var(--color-bg)",
        surface: "var(--color-surface)",
        border: "var(--color-border)",
        "border-strong": "var(--color-border-strong)",
        accent: "var(--color-accent)",
        "risk-low": "var(--color-risk-low)",
        "risk-low-bg": "var(--color-risk-low-bg)",
        "risk-medium": "var(--color-risk-medium)",
        "risk-medium-bg": "var(--color-risk-medium-bg)",
        "risk-high": "var(--color-risk-high)",
        "risk-high-bg": "var(--color-risk-high-bg)",
      },
      fontFamily: {
        sans: ["IBM Plex Sans", "system-ui", "sans-serif"],
        mono: ["IBM Plex Mono", "ui-monospace", "monospace"],
      },
    },
  },
  plugins: [],
};
