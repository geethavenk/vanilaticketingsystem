import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

export default defineConfig({
  plugins: [react()],
  test: {
    environment: "jsdom",
    globals: true,
    setupFiles: "./src/test/setup.js",
  },
  server: {
    port: 5173,
    // Dev-only: talk to the local FastAPI without CORS juggling.
    // Dev-only: /api/v1/* is passed through untouched to the local FastAPI,
    // which serves the same prefix — so dev and prod URLs match exactly.
    proxy: {
      "/api": { target: "http://localhost:8000", changeOrigin: true },
    },
  },
});
