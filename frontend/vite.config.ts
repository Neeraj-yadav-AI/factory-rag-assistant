import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

// The browser only talks to /api on its own origin. Vite (here) and nginx (in Docker) pass it on
// to FastAPI, so the API needs no CORS settings.
export default defineConfig({
  plugins: [react()],
  server: {
    proxy: {
      "/api": {
        target: "http://127.0.0.1:8000",
        rewrite: (path) => path.replace(/^\/api/, ""),
      },
    },
  },
});
