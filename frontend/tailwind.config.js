/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      fontFamily: { sans: ["Inter", "system-ui", "sans-serif"] },
      colors: {
        // Единая палитра: нейтральный сланец + один основной синий + приглушённый светофор.
        // Красный бренда — только логотип и активный пункт навигации.
        canvas: "#F4F6F9",
        line: "#E2E8F0",
        ink: { DEFAULT: "#0F172A", soft: "#475569", mute: "#64748B" },
        brand: { DEFAULT: "#E21A1A", dark: "#B91515", soft: "#FDECEC" },
        primary: { DEFAULT: "#2D5FA6", dark: "#234C86", soft: "#EAF0F8", line: "#C9D7EB" },
        good: { DEFAULT: "#2F8A5B", text: "#23704A", soft: "#E4F2EA" },
        reserve: { DEFAULT: "#D08C1E", text: "#94600E", soft: "#FBF1DE" },
        low: { DEFAULT: "#C2413A", text: "#A3332D", soft: "#F9E4E2" },
        nodata: { DEFAULT: "#94A3B8", text: "#64748B", soft: "#EEF2F6" },
        avg: { DEFAULT: "#8A9BB5", text: "#5B6B85", soft: "#EEF2F7" },
      },
      boxShadow: { card: "0 1px 2px rgba(16,24,40,0.04)" },
    },
  },
  plugins: [],
};
