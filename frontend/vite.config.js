import react from "@vitejs/plugin-react";
import { defineConfig, loadEnv } from "vite";

export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, process.cwd(), "SURBUS_");
  const target = env.SURBUS_API_ORIGIN || "http://10.42.0.190:10001";
  const proxy = {
    "/api/v1/": { target, changeOrigin: true, proxyTimeout: 10000 },
  };

  return { plugins: [react()], server: { proxy }, preview: { proxy } };
});
