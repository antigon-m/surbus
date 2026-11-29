import { existsSync } from "node:fs";
import { join, resolve } from "node:path";
import react from "@vitejs/plugin-react";
import { defineConfig, loadEnv } from "vite";
import { compressStaticAssets } from "./vite/compressStaticAssets.js";

const TILE_PATTERN = /^\/map-tiles\/(\d{1,2})\/(\d{1,5})\/(\d{1,5})\.png$/;

export default defineConfig(({ mode, isPreview }) => {
  const env = loadEnv(mode, process.cwd(), "SURBUS_");
  const target = env.SURBUS_API_ORIGIN || "http://10.42.0.190:10001";
  const apiProxy = {
    // Import may process several xlsx files; the default 10 s is too short.
    "/api/v1/": { target, changeOrigin: true, proxyTimeout: 120000 },
  };

  // Скачанные тайлы лежат в `public` при dev и в собранном `dist` при preview.
  const tileDir = resolve(process.cwd(), isPreview ? "dist" : "public");

  const tileProxy = {
    "^/map-tiles/[0-9]{1,2}/[0-9]{1,5}/[0-9]{1,5}\\.png$": {
      target: "https://tile.openstreetmap.org",
      changeOrigin: true,
      proxyTimeout: 10000,
      rewrite: (path) => path.slice("/map-tiles".length),
      // Vite регистрирует прокси раньше отдачи public-файлов, поэтому без
      // проверки существования прокси перехватывал бы и уже скачанные тайлы.
      // Возврат строки означает `next()` — файл отдаст статика; `undefined` —
      // проксировать (тайла нет, берём из OpenStreetMap).
      bypass(request) {
        const path = request.url?.split("?")[0] ?? "";
        const match = TILE_PATTERN.exec(path);
        if (!match) return false;
        const [, z, x, y] = match;
        return existsSync(join(tileDir, "map-tiles", z, x, `${y}.png`))
          ? request.url
          : undefined;
      },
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
    server: {
      // Тайлы — статические ассеты: не отдаём их chokidar'у, иначе десятки
      // тысяч PNG замедляют запуск dev-сервера и расходуют inotify-вотчеры.
      watch: { ignored: ["**/public/map-tiles/**"] },
      proxy: {
        "/api/v1/": { target, changeOrigin: true, proxyTimeout: 10000 },
        ...tileProxy,
      },
    },
    preview: {
      proxy: {
        "/api/v1/": { target, changeOrigin: true, proxyTimeout: 10000 },
        ...tileProxy,
      },
    },
  };
});
