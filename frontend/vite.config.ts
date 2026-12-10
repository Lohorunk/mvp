import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

export default defineConfig({
  plugins: [react()],
  // статическая демо-версия открывается из любой подпапки
  base: process.env.VITE_STATIC_DEMO === "1" ? "./" : "/",
  server: {
    port: 5173,
    proxy: { "/api": { target: process.env.VITE_API_PROXY ?? "http://localhost:8000", changeOrigin: true } },
  },
  build: { chunkSizeWarningLimit: 1200, assetsInlineLimit: 0 },
});
