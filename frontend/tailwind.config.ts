import type { Config } from "tailwindcss";

const config: Config = {
  content: ["./app/**/*.{ts,tsx}", "./components/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        app: "#f5f5f7",
        surface: "#ffffff",
        "surface-muted": "#f7f7f9",
        ink: "#1d1d1f",
        muted: "#6e6e73",
        separator: "#d2d2d7",
        tree: "#087f5b",
        "tree-soft": "#e8f5ef",
        "tree-dark": "#075c46",
        focus: "#0071e3",
        pruned: "#8e8e93",
        clay: "#b96d4f",
      },
      fontFamily: {
        display: ["Georgia", "serif"],
        body: ["ui-sans-serif", "system-ui", "sans-serif"],
      },
    },
  },
  plugins: [],
};

export default config;
