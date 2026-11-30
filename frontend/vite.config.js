import { defineConfig, loadEnv } from "vite";
import react from "@vitejs/plugin-react";
import { fileURLToPath } from "node:url";

const projectRoot = fileURLToPath(new URL("..", import.meta.url));

export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, projectRoot, "VITE_");

  return {
    envDir: projectRoot,
    plugins: [react()],
    server: {
      fs: {
        allow: [projectRoot],
      },
      proxy: {
        "/api": {
          // Local API server; override with API_PROXY_TARGET=http://127.0.0.1:8765 if 8000 is taken.
          target: process.env.API_PROXY_TARGET || "http://localhost:8000",
          changeOrigin: true,
        },
      },
    },
    define: {
      "import.meta.env.VITE_API_BASE_URL": JSON.stringify(
        env.VITE_API_BASE_URL || "/api",
      ),
    },
  };
});
