import react from "@vitejs/plugin-react";
import { defineConfig, loadEnv } from "vite";
import { compressStaticAssets } from "./vite/compressStaticAssets.js";

export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, process.cwd(), "SURBUS_");
  const target = env.SURBUS_API_ORIGIN || "http://10.42.0.190:10001";
  const apiProxy = {
    // Import may process several xlsx files; the default 10 s is too short.
    "/api/v1/": { target, changeOrigin: true, proxyTimeout: 120000 },
  };
  const tileProxy = {
    "^/map-tiles/[0-9]{1,2}/[0-9]{1,5}/[0-9]{1,5}\\.png$": {
      target: "https://tile.openstreetmap.org",
      changeOrigin: true,
      proxyTimeout: 10000,
      rewrite: (path) => path.slice("/map-tiles".length),
      bypass: (request) =>
        request.method === "GET" || request.method === "HEAD"
          ? undefined
          : false,
      configure(proxy) {
        proxy.on("proxyReq", (request) => {
          request.setHeader(
            "User-Agent",
            "SurbusDev (+https://github.com/antigon-m/surbus)",
          );
          for (const name of [
            "authorization",
            "cookie",
            "cache-control",
            "pragma",
          ]) {
            request.removeHeader(name);
          }
        });
      },
    },
  };

  return {
    plugins: [react(), compressStaticAssets()],
    server: { proxy: { ...apiProxy, ...tileProxy } },
    preview: { proxy: { ...apiProxy, ...tileProxy } },
  };
});
