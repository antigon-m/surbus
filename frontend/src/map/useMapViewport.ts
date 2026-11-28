import { useEffect, type RefObject } from "react";
import L from "leaflet";
import type { MapPanel } from "./types";
import { fitMap } from "./fitMap";

export function useMapViewport({
  map,
  host,
  directory,
  selectedPaths,
  showDirectory,
  overviewBounds,
  stopId,
  stopLat,
  stopLng,
  activePanel,
}: {
  map: RefObject<L.Map | null>;
  host: RefObject<HTMLDivElement | null>;
  directory: RefObject<HTMLElement | null>;
  selectedPaths?: L.LatLngTuple[][];
  showDirectory: boolean;
  overviewBounds: L.LatLngBounds;
  stopId: string;
  stopLat?: number;
  stopLng?: number;
  activePanel: MapPanel | null;
}) {
  useEffect(() => {
    const instance = map.current;
    const container = host.current;
    if (!instance || !container) return;
    if (selectedPaths && !selectedPaths.length && !stopId) return;
    const bounds = selectedPaths?.length
      ? L.latLngBounds(selectedPaths.flat())
      : overviewBounds;
    const fit = () => {
      instance.invalidateSize({ pan: false });
      if (!stopId) fitMap(instance, bounds, directory.current);
    };
    const resize = new ResizeObserver(fit);
    resize.observe(container);
    return () => resize.disconnect();
  }, [
    map,
    host,
    directory,
    selectedPaths,
    showDirectory,
    overviewBounds,
    stopId,
  ]);

  useEffect(() => {
    const instance = map.current;
    if (!instance || stopLat === undefined || stopLng === undefined) return;
    const { x, y } = instance.getSize();
    const panel = activePanel && document.getElementById(`map-${activePanel}`);
    const cover = panel ? panel.getBoundingClientRect() : null;
    const target = L.point(x / 2, y / 2);
    if (cover) {
      if (cover.left > x * 0.35) target.x = cover.left / 2;
      else if (activePanel === "objects") target.y = (cover.top + 55) / 2;
      else if (cover.bottom < y - 70) target.y = (cover.bottom + y) / 2;
    }
    instance.panTo(
      instance.unproject(
        instance
          .project([stopLat, stopLng])
          .add(L.point(x / 2, y / 2).subtract(target)),
      ),
      { animate: false },
    );
  }, [map, activePanel, stopId, stopLat, stopLng]);
}
