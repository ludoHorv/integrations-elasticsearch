// @ts-nocheck

import { defineConfig } from "vite";
import vue from "@vitejs/plugin-vue";
import viteBasicSslPlugin from "@vitejs/plugin-basic-ssl";

// https://vitejs.dev/config/
export default defineConfig({
  build: {
    outDir: "panels/elasticsearch_integration",
  },
  base: "/elasticsearch_integration",
  server: {
    host: "127.0.0.1",
    https: false,
    port: 8084,
    // inotify events don't cross the Windows bind mount; poll instead,
    // and keep the poll set small — stat-ing .venv/panels over 9p is very slow
    watch: {
      usePolling: true,
      interval: 500,
      ignored: [
        "**/.venv/**",
        "**/panels/**",
        "**/nodes/**",
        "**/scripts/**",
        "**/__pycache__/**",
        "**/certs/**",
      ],
    },
  },
  optimizeDeps: {
    include: [
      "lodash",
      "@dataloop-ai/components",
      "flat",
      "highlight.js",
      "sortablejs",
      "@dataloop-ai/jssdk",
      "tokenizr",
    ],
    exclude: ["node_modules", "./node_modules", "dist", "./dist"],
  },
  resolve: {
    alias: {
      "@": "/src",
    },
  },
  plugins: [viteBasicSslPlugin(), vue()],
  test: {
    environment: "jsdom",
    setupFiles: ["tests/setup.js"],
    deps: {
      inline: ["vitest-canvas-mock"],
    },
    coverage: {
      reporter: ["lcovonly", "text"],
    },
  },
});
