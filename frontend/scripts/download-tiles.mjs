/**
 * Скачать тайлы OpenStreetMap для области, где проходят маршруты.
 *
 * Скрипт берёт геометрию всех маршрутов из бэкенда (`/api/v1/routes/geometry`),
 * вычисляет ограничивающий прямоугольник, добавляет отступ и скачивает тайлы
 * для каждого масштаба `TILES_MIN_ZOOM..TILES_MAX_ZOOM` в `public/map-tiles`.
 * Дальше их отдаёт статика, а к OSM фронтенд обращается только за пределами
 * этой области.
 *
 * Запуск:
 *
 *   npm run tiles:download
 *
 * Переменные окружения:
 *   SURBUS_API_ORIGIN  адрес бэкенда (по умолчанию http://127.0.0.1:8000)
 *   TILES_MIN_ZOOM     минимальный масштаб (по умолчанию 11)
 *   TILES_MAX_ZOOM     максимальный масштаб (по умолчанию 16)
 *   TILES_PADDING      отступ вокруг области в градусах (по умолчанию 0.01)
 *   TILES_CONCURRENCY  одновременных запросов (по умолчанию 6)
 *   TILES_URL          шаблон URL тайла (по умолчанию OSM)
 *
 * Тайлы не коммитятся: каталог `public/map-tiles` в `.gitignore`, его
 * генерируют локально или при развёртывании.
 */

import { access, mkdir, writeFile } from "node:fs/promises";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const HERE = dirname(fileURLToPath(import.meta.url));
const ROOT = dirname(HERE);
const OUT_DIR = join(ROOT, "public", "map-tiles");

const API_ORIGIN = process.env.SURBUS_API_ORIGIN || "http://127.0.0.1:8000";
const MIN_ZOOM = Number(process.env.TILES_MIN_ZOOM ?? 11);
const MAX_ZOOM = Number(process.env.TILES_MAX_ZOOM ?? 16);
const PADDING = Number(process.env.TILES_PADDING ?? 0.01);
const CONCURRENCY = Math.max(1, Number(process.env.TILES_CONCURRENCY ?? 6));
const TILE_URL =
  process.env.TILES_URL || "https://tile.openstreetmap.org/{z}/{x}/{y}.png";
const USER_AGENT = "SurbusTileCache/1.0 (+https://github.com/antigon-m/surbus)";

if (
  !Number.isInteger(MIN_ZOOM) ||
  !Number.isInteger(MAX_ZOOM) ||
  MIN_ZOOM > MAX_ZOOM
) {
  throw new Error(
    "Некорректный диапазон масштабов TILES_MIN_ZOOM..TILES_MAX_ZOOM",
  );
}

function lngToX(lng, zoom) {
  return Math.floor(((lng + 180) / 360) * 2 ** zoom);
}

function latToY(lat, zoom) {
  const radians = (lat * Math.PI) / 180;
  const value = Math.log(Math.tan(radians) + 1 / Math.cos(radians));
  return Math.floor(((1 - value / Math.PI) / 2) * 2 ** zoom);
}

async function readBoundingBox() {
  const url = `${API_ORIGIN}/api/v1/routes/geometry`;
  const response = await fetch(url);
  if (!response.ok)
    throw new Error(
      `Не удалось получить геометрию маршрутов: ${response.status} ${url}`,
    );
  const routes = await response.json();
  if (!Array.isArray(routes))
    throw new Error("Неожиданный ответ /routes/geometry");

  const box = {
    minLat: Infinity,
    maxLat: -Infinity,
    minLng: Infinity,
    maxLng: -Infinity,
  };
  function add(lat, lng) {
    if (!Number.isFinite(lat) || !Number.isFinite(lng)) return;
    if (lat < box.minLat) box.minLat = lat;
    if (lat > box.maxLat) box.maxLat = lat;
    if (lng < box.minLng) box.minLng = lng;
    if (lng > box.maxLng) box.maxLng = lng;
  }
  for (const route of routes) {
    for (const subroute of route.subroutes ?? []) {
      for (const point of subroute.points ?? []) add(point.lat, point.lng);
      for (const station of subroute.stations ?? [])
        add(station.lat, station.lng);
    }
  }
  if (!Number.isFinite(box.minLat))
    throw new Error("В геометрии маршрутов нет координат");

  return {
    minLat: box.minLat - PADDING,
    maxLat: box.maxLat + PADDING,
    minLng: box.minLng - PADDING,
    maxLng: box.maxLng + PADDING,
  };
}

function tileRange(box, zoom) {
  const maxIndex = 2 ** zoom - 1;
  return {
    minX: Math.max(0, lngToX(box.minLng, zoom)),
    maxX: Math.min(maxIndex, lngToX(box.maxLng, zoom)),
    // В тайлах ось Y растёт сверху вниз: север даёт меньший индекс.
    minY: Math.max(0, latToY(box.maxLat, zoom)),
    maxY: Math.min(maxIndex, latToY(box.minLat, zoom)),
  };
}

async function fileExists(path) {
  try {
    await access(path);
    return true;
  } catch {
    return false;
  }
}

async function downloadTile(zoom, x, y, stats) {
  const path = join(OUT_DIR, String(zoom), String(x), `${y}.png`);
  if (await fileExists(path)) {
    stats.skipped += 1;
    return;
  }
  const url = TILE_URL.replace("{z}", String(zoom))
    .replace("{x}", String(x))
    .replace("{y}", String(y));
  const response = await fetch(url, {
    headers: { "User-Agent": USER_AGENT, Accept: "image/png" },
  });
  if (response.status === 404) {
    stats.missing += 1;
    return;
  }
  if (!response.ok)
    throw new Error(`Тайл ${zoom}/${x}/${y}: HTTP ${response.status}`);
  const buffer = Buffer.from(await response.arrayBuffer());
  await mkdir(dirname(path), { recursive: true });
  await writeFile(path, buffer);
  stats.saved += 1;
}

async function runPool(tasks) {
  let cursor = 0;
  async function worker() {
    while (cursor < tasks.length) {
      const task = tasks[cursor++];
      await task();
    }
  }
  await Promise.all(Array.from({ length: CONCURRENCY }, worker));
}

async function main() {
  console.log(`Бэкенд: ${API_ORIGIN}`);
  const box = await readBoundingBox();
  console.log(
    "Область: " +
      `широта ${box.minLat.toFixed(4)}..${box.maxLat.toFixed(4)}, ` +
      `долгота ${box.minLng.toFixed(4)}..${box.maxLng.toFixed(4)}`,
  );

  const stats = { saved: 0, skipped: 0, missing: 0 };
  const tasks = [];
  let planned = 0;
  for (let zoom = MIN_ZOOM; zoom <= MAX_ZOOM; zoom += 1) {
    const range = tileRange(box, zoom);
    const count = (range.maxX - range.minX + 1) * (range.maxY - range.minY + 1);
    planned += count;
    console.log(`z${zoom}: ${count} тайлов`);
    for (let x = range.minX; x <= range.maxX; x += 1) {
      for (let y = range.minY; y <= range.maxY; y += 1) {
        tasks.push(() => downloadTile(zoom, x, y, stats));
      }
    }
  }

  console.log(`Всего тайлов: ${planned}, параллельно: ${CONCURRENCY}`);
  await runPool(tasks);

  console.log(
    `Готово: скачано ${stats.saved}, уже было ${stats.skipped}, ` +
      `без тайла ${stats.missing}. Каталог: ${OUT_DIR}`,
  );
}

await main();
