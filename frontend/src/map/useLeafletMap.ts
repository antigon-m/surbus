import { useEffect, useRef, useState, type RefObject } from "react";
import L from "leaflet";
import "leaflet/dist/leaflet.css";
import { fitMap } from "./fitMap";

export const cityBounds = L.latLngBounds(
  [61.238835, 73.343383],
  [61.279402, 73.448464],
).pad(0.13);

const tileUrl =
  import.meta.env.DEV || import.meta.env.VITE_PROXY_MAP_TILES === "1"
    ? "/map-tiles/{z}/{x}/{y}.png"
    : "https://tile.openstreetmap.org/{z}/{x}/{y}.png";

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
    });
    instance.attributionControl.setPrefix(false);
    const tiles = L.tileLayer(tileUrl, {
      attribution:
        '<a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noopener noreferrer">© OpenStreetMap</a>',
      className: "city-basemap-layer",
      maxZoom: 16,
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
