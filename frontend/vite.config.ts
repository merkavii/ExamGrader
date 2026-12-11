import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

const metaUrl = (import.meta as ImportMeta & { url: string }).url;
const srcPath = decodeURIComponent(new URL("./src", metaUrl).pathname).replace(
  /^\/([A-Za-z]:)/,
  "$1"
);

// * تنظیمات Vite: افزونه React + alias برای import های تمیز (@/components/...)
export default defineConfig({
  plugins: [react()],
  resolve: {
    alias: {
      "@": srcPath,
    },
  },
  server: {
    port: 5173,
  },
});
