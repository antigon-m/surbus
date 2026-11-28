import { readFile, stat } from "node:fs/promises";
import { resolve } from "node:path";
import { promisify } from "node:util";
import { gzip } from "node:zlib";

const compress = promisify(gzip);
const demoPath = "/demo/network.json";
const assetPath = /^\/assets\/[\w.-]+\.(?:js|css)$/;

function acceptsGzip(value = "") {
  return value
    .split(",")
    .some(
      (entry) =>
        /^gzip\s*(?:;|$)/i.test(entry.trim()) &&
        !/;\s*q=0(?:\.0+)?\s*$/i.test(entry),
    );
}

function serveCompressed(directory, base, preview) {
  const cache = new Map();
  return async (request, response, next) => {
    const url = request.url?.split("?")[0];
    if (!url?.startsWith(base) || !["GET", "HEAD"].includes(request.method))
      return next();
    const path = `/${url.slice(base.length)}`;
    const demo = path === demoPath;
    if (
      (!demo && !(preview && assetPath.test(path))) ||
      !acceptsGzip(request.headers["accept-encoding"])
    )
      return next();

    const filename = resolve(directory, `.${path}`);
    try {
      const info = await stat(filename);
      const etag = `W/"gzip-${info.size}-${info.mtimeMs}"`;
      let entry = cache.get(filename);
      if (entry?.etag !== etag) {
        entry = {
          etag,
          body: readFile(filename).then((bytes) => compress(bytes)),
        };
        cache.set(filename, entry);
      }
      const body = await entry.body;
      response.setHeader("Vary", "Accept-Encoding");
      response.setHeader("ETag", etag);
      response.setHeader(
        "Cache-Control",
        demo ? "no-cache" : "public, max-age=31536000, immutable",
      );
      if (request.headers["if-none-match"] === etag) {
        response.statusCode = 304;
        response.end();
        return;
      }
      response.setHeader("Content-Encoding", "gzip");
      response.setHeader("Content-Length", body.length);
      response.setHeader(
        "Content-Type",
        demo
          ? "application/json"
          : path.endsWith(".css")
            ? "text/css"
            : "text/javascript",
      );
      response.end(request.method === "HEAD" ? undefined : body);
    } catch {
      cache.delete(filename);
      next();
    }
  };
}

export function compressStaticAssets() {
  return {
    name: "surbus:compress-static-assets",
    configureServer(server) {
      if (server.config.publicDir)
        server.middlewares.use(
          serveCompressed(server.config.publicDir, server.config.base, false),
        );
    },
    configurePreviewServer(server) {
      const { root, build, base } = server.config;
      server.middlewares.use(
        serveCompressed(resolve(root, build.outDir), base, true),
      );
    },
  };
}
