import type { Config } from "tailwindcss";

const config: Config = {
  content: ["./app/**/*.{ts,tsx}", "./components/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        base: {
          bg: "#12141A",
          panel: "#1A1D24",
          border: "#262A33",
        },
        signal: {
          live: "#5EEAD4",
          attention: "#F5A623",
          error: "#F87171",
        },
        ink: {
          primary: "#EDEFF4",
          muted: "#8B92A3",
        },
      },
      fontFamily: {
        sans: ["var(--font-sans)", "ui-sans-serif", "system-ui"],
        mono: ["var(--font-mono)", "ui-monospace", "monospace"],
      },
    },
  },
  plugins: [],
};

export default config;
