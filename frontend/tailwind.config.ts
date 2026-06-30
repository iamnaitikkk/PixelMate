import type { Config } from "tailwindcss";

const config: Config = {
  content: ["./app/**/*.{ts,tsx}", "./components/**/*.{ts,tsx}"],
  darkMode: "class",
  theme: {
    extend: {
      colors: {
        ink: "#12151f",
        mint: "#38d996",
        coral: "#ff6b6b",
        amber: "#f8c14a",
        sky: "#54a7ff",
      },
      boxShadow: {
        crisp: "6px 6px 0 #12151f",
        "crisp-white": "6px 6px 0 #ffffff",
      },
      fontFamily: {
        pixel: ["var(--font-pixel)", "monospace"],
      },
    },
  },
  plugins: [],
};

export default config;
