import react from "@vitejs/plugin-react";
import { defineConfig } from "vitest/config";

export default defineConfig({
  plugins: [react()],
  server: {
    // In development, /api goes to the local API, so the browser sees a single origin.
    proxy: {
      "/api": {
        target: "http://127.0.0.1:8000",
        rewrite: (path) => path.replace(/^\/api/, ""),
      },
    },
  },
  build: {
    // MapLibre alone is about 1 MB minified, and the map can't show anything without it, so
    // splitting it into its own file wouldn't make the first load any faster.
    chunkSizeWarningLimit: 1500,
  },
  test: {
    environment: "jsdom",
    // Threads start much faster than separate processes, especially where antivirus software
    // scans every file a new process opens.
    pool: "threads",
    setupFiles: ["./src/test/setup.ts"],
  },
});
