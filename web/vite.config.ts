import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

// The browser only talks to Vite, which forwards /api: same origin, like in production.
export default defineConfig({
  plugins: [react()],
  // The Content-Security-Policy only allows files, not inlined data: fonts.
  build: { assetsInlineLimit: 0 },
  server: {
    port: 5173,
    strictPort: true, // the address is registered in Discord as the login redirect
    proxy: { "/api": "http://127.0.0.1:8000" },
  },
});
