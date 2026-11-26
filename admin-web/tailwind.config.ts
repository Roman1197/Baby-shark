import type { Config } from "tailwindcss";

const config: Config = {
  content: ["./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        ink: "#1f2a37",
        calm: { 50: "#f2f7f7", 100: "#dcebea", 500: "#3f8f8a", 600: "#2f726e", 700: "#255b58" },
        motor: "#e7a35b",
        sensory: "#7d8fe0",
        language: "#5fb39a",
        social: "#e07d9a",
      },
    },
  },
  plugins: [],
};
export default config;
