import { useEffect, useRef, useState, type RefObject } from "react";
import L from "leaflet";
import "leaflet/dist/leaflet.css";
import { fitMap } from "./fitMap";

export const cityBounds = L.latLngBounds(
  [61.238835, 73.343383],
  [61.279402, 73.448464],
).pad(0.13);

/**
 * Подложка карты.
 *
 * Тайлы хранятся локально в `public/map-tiles` (их скачивает скрипт
 * `npm run tiles:download`) и отдаются статикой без обращений к
 * OpenStreetMap. Если тайла нет (вне загруженной области) срабатывает
 * `tileerror` и он догружается напрямую с OSM — так сеть трогается только
 * при выходе за границы маршрутов. `VITE_TILES_MODE=osm` возвращает прежнее
 * поведение (всегда с OSM).
 */
const LOCAL_TILE_URL = "/map-tiles/{z}/{x}/{y}.png";
const REMOTE_TILE_URL = "https://tile.openstreetmap.org/{z}/{x}/{y}.png";
const remoteTilesOnly = import.meta.env.VITE_TILES_MODE === "osm";
const tileUrl = remoteTilesOnly ? REMOTE_TILE_URL : LOCAL_TILE_URL;

/** Догрузить отсутствующий локальный тайл напрямую с OpenStreetMap. */
function fallbackToOsm(tiles: L.TileLayer) {
  if (remoteTilesOnly) return;
  tiles.on("tileerror", (event) => {
    const tile = event.tile;
    if (!(tile instanceof HTMLImageElement) || tile.dataset.osmFallback) return;
    tile.dataset.osmFallback = "1";
    const { z, x, y } = event.coords;
    tile.src = `https://tile.openstreetmap.org/${z}/${x}/${y}.png`;
  });
}

export function useLeafletMap(directory: RefObject<HTMLElement | null>) {
  const host = useRef<HTMLDivElement>(null);
  const map = useRef<L.Map>(null);
  const network = useRef<L.LayerGroup>(null);
  const [missingBase, setMissingBase] = useState(false);
  useEffect(() => {
    if (!host.current) return;
    const instance = L.map(host.current, {
      zoomControl: false,
      scrollWheelZoom: true,
      minZoom: 6,
      maxZoom: 16,
      zoomSnap: 0.25,
      fadeAnimation: false,
      // Полилинии маршрутов и связи остановок рисуем на canvas: это заметно
      // дешевле SVG при сотнях линий с тысячами точек.
      preferCanvas: true,
    });
    instance.attributionControl.setPrefix(false);
    const tiles = L.tileLayer(tileUrl, {
      attribution:
        '<a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noopener noreferrer">© OpenStreetMap</a>',
      className: "city-basemap-layer",
      maxZoom: 16,
      maxNativeZoom: 16,
      // Не грузим тайлы, пока карту тащат или зумируют: меньше запросов и
      // меньше работы в главном потоке.
      updateWhenIdle: true,
      updateWhenZooming: false,
      keepBuffer: 2,
      detectRetina: false,
    });
    let loadedTiles = 0;
    tiles.on("loading", () => {
      loadedTiles = 0;
    });
    tiles.on("tileload", () => {
      loadedTiles++;
      setMissingBase(false);
    });
    tiles.on("load", () => setMissingBase(loadedTiles === 0));
    fallbackToOsm(tiles);
    tiles.addTo(instance);
    L.control
      .scale({ imperial: false, position: "bottomleft" })
      .addTo(instance);
    map.current = instance;
    network.current = L.layerGroup().addTo(instance);
    fitMap(instance, cityBounds, directory.current);
    return () => {
      instance.remove();
      map.current = null;
      network.current = null;
    };
  }, [directory]);

  return { host, map, network, missingBase };
}
