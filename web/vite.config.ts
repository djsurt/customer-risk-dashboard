import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import tailwindcss from "@tailwindcss/vite";

export default defineConfig({
  plugins: [react(), tailwindcss()],
  server: {
    port: 5173,
    proxy: {
      // Same-origin during dev; SSE streams through fine.
      "/api": { target: "http://localhost:8000", changeOrigin: true },
    },
  },
});
