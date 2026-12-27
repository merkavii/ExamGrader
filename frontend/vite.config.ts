import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

const metaUrl = (import.meta as ImportMeta & { url: string }).url;
const srcPath = decodeURIComponent(new URL("./src", metaUrl).pathname).replace(
  /^\/([A-Za-z]:)/,
  "$1"
);

// * تنظیمات Vite: افزونه React + alias برای import های تمیز + تقسیم باندل برای سرعت بیشتر
export default defineConfig({
  plugins: [react()],
  resolve: {
    alias: {
      "@": srcPath,
    },
  },
  build: {
    rollupOptions: {
      output: {
        manualChunks: {
          "react-vendor": ["react", "react-dom", "react-router-dom"],
          recharts: ["recharts"],
          "radix-ui": [
            "@radix-ui/react-dialog",
            "@radix-ui/react-select",
            "@radix-ui/react-tabs",
            "@radix-ui/react-label",
            "@radix-ui/react-separator",
            "@radix-ui/react-slot",
          ],
          "tanstack-query": ["@tanstack/react-query"],
        },
      },
    },
  },
  server: {
    port: 5173,
  },
});
