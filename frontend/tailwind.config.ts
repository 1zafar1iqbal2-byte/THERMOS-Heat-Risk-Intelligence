import type { Config } from "tailwindcss";

const config: Config = {
  content: ["./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        base: "#0b0f1a",
        panel: "#141a28",
        elev: "#1a2233",
        edge: "#1e2738",
        ink: "#e8edf5",
        muted: "#7c89a0",
        heat: { amber: "#f59e0b", red: "#ef4444" },
        risk: { Low: "#10b981", Moderate: "#f59e0b", High: "#f97316", Extreme: "#ef4444" },
      },
      fontFamily: {
        display: ['"Space Grotesk"', "system-ui", "sans-serif"],
        sans: ['"IBM Plex Sans"', "system-ui", "sans-serif"],
        mono: ['"JetBrains Mono"', "ui-monospace", "monospace"],
      },
    },
  },
  plugins: [],
};
export default config;
