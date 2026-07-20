import path from "node:path"
import { defineConfig } from "vite"
import react from "@vitejs/plugin-react"
import tailwindcss from "@tailwindcss/vite"
import { VitePWA } from "vite-plugin-pwa"

export default defineConfig({
  plugins: [
    react(),
    tailwindcss(),
    VitePWA({
      registerType: "autoUpdate",
      injectRegister: "auto",
      // Application assets may be cached, but authenticated financial API
      // responses must never be written to a shared browser cache.
      workbox: {
        globPatterns: ["**/*.{js,css,html,ico,png,svg,woff2}"],
      },
      manifest: {
        name: "MOR Finance",
        short_name: "MOR",
        description: "AI-assisted finance operations for modern teams.",
        theme_color: "#0f172a",
        background_color: "#ffffff",
        display: "standalone",
        start_url: "/",
        icons: [{ src: "/brand-mark.svg", sizes: "any", type: "image/svg+xml", purpose: "any maskable" }],
      },
      // Never install a service worker during local development. A previously
      // cached app shell made old titles, favicons, and screens survive edits.
      devOptions: { enabled: false },
    }),
  ],
  resolve: {
    alias: { "@": path.resolve(__dirname, "./src") },
  },
  server: {
    // Proxy API calls to the Django backend so the browser stays same-origin
    // (no CORS config needed on the backend for local dev).
    proxy: {
      "/api": { target: "http://localhost:8000", changeOrigin: true },
    },
  },
})
