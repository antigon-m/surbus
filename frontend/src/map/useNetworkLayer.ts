import { useEffect, type RefObject } from "react";
import L from "leaflet";
import { percent } from "../analytics/format";
import { heatLevel } from "../analytics/metrics";
import type { Group } from "../analytics/model";
import type { MapRoute, MapStop, RouteDirection } from "../transport/model";
import { heatTones } from "./heatTones";
import { projectDirection } from "./routeDirections";
import { groupStops } from "./stopClustering";
import { stopClusterMarker, stopMarker } from "./stopMarkers";
import { separateStopPlatforms } from "./stopPlatforms";
import type { MapLayer } from "./types";

export function useNetworkLayer({
  map,
  network,
  selectedRoute,
  selectedDirection,
  selectedStop,
  displayLayer,
  routeRates,
  stopRates,
  onSelect,
  routes,
  visibleStops,
  drawAll,
}: {
  map: RefObject<L.Map | null>;
  network: RefObject<L.LayerGroup | null>;
  selectedRoute?: MapRoute;
  selectedDirection?: RouteDirection;
  selectedStop?: MapStop;
  displayLayer: MapLayer;
  routeRates: ReadonlyMap<number, number | null>;
  stopRates: ReadonlyMap<number, number | null>;
  onSelect: (group: Group, id: string) => void;
  routes: MapRoute[];
  visibleStops: MapStop[];
  drawAll: boolean;
}) {
  useEffect(() => {
    const currentMap = map.current;
    const layer = network.current;
    if (!currentMap || !layer) return;
    const instance = currentMap;
    layer.clearLayers();
    const routeLayer = L.layerGroup().addTo(layer);
    const directionLayer = L.layerGroup().addTo(layer);
    const stationLayer = L.layerGroup().addTo(layer);

    function drawRoute(route: MapRoute, target: L.LayerGroup) {
      const active = selectedRoute?.id === route.id;
      const directions =
        active && selectedDirection ? [selectedDirection] : route.directions;
      const paths = directions
        .map(({ path }) => path)
        .filter((path) => path.length > 1);
      const routeColor = route.color;
      if (!paths.length || (!drawAll && route.id !== selectedRoute?.id)) return;
      const anchor = route.label ?? paths[0][Math.floor(paths[0].length / 2)];
      const rate = routeRates.get(route.id) ?? null;
      const color =
        displayLayer === "route"
          ? heatTones[heatLevel(rate)].color
          : routeColor;
      const muted =
        Boolean(selectedRoute && !active) ||
        Boolean(
          selectedStop &&
          route.stopIds &&
          !route.stopIds.includes(selectedStop.id),
        );
      const separateLines =
        active && displayLayer !== "stop" && paths.length > 1;
      const projected =
        active && displayLayer !== "stop"
          ? paths.map((path) =>
              projectDirection(instance, path, separateLines ? 4 : 0),
            )
          : [];
      const lines = projected.length
        ? projected.map(({ line }) => line)
        : paths;
      const width = separateLines
        ? 4
        : displayLayer === "route"
          ? active
            ? 9
            : 7
          : active
            ? 6
            : 4;
      L.polyline(lines, {
        color: "#fff",
        weight: width + 3,
        opacity: muted || displayLayer === "stop" ? 0.28 : 0.95,
        interactive: false,
      }).addTo(target);
      L.polyline(lines, {
        color,
        weight: width,
        opacity: muted ? 0.25 : displayLayer === "stop" ? 0.3 : 0.94,
        dashArray:
          displayLayer === "route" && rate === null ? "4 7" : undefined,
        bubblingMouseEvents: false,
        className: "route-line",
      })
        .on("click", () => onSelect("route", String(route.id)))
        .addTo(target);
      for (const { position, angle } of projected.flatMap(
        ({ arrows }) => arrows,
      )) {
        const arrow = document.createElement("span");
        arrow.style.setProperty("--direction-color", color);
        arrow.style.rotate = `${angle}deg`;
        L.marker(position, {
          icon: L.divIcon({
            className: "route-direction-arrow",
            html: arrow,
            iconSize: [14, 14],
            iconAnchor: [7, 7],
          }),
          interactive: false,
          keyboard: false,
          zIndexOffset: -200,
        }).addTo(target);
      }
      if (!muted && displayLayer !== "stop") {
        const badge = document.createElement("span");
        badge.textContent =
          displayLayer === "route"
            ? `№${route.number} · ${percent(rate)}`
            : route.number;
        badge.style.setProperty("--route-color", color);
        L.marker(anchor, {
          icon: L.divIcon({
            className: "route-label",
            html: badge,
            iconSize: displayLayer === "route" ? [66, 22] : [22, 20],
            iconAnchor: displayLayer === "route" ? [33, 11] : [11, 10],
          }),
          interactive: false,
          keyboard: false,
          zIndexOffset: -100,
        }).addTo(target);
      }
    }

    const refreshDirection = () => {
      if (!selectedRoute) return;
      directionLayer.clearLayers();
      drawRoute(selectedRoute, directionLayer);
    };
    if (drawAll) {
      for (const route of routes) {
        if (route.id !== selectedRoute?.id) drawRoute({ ...route }, routeLayer);
      }
    }

    let zoom = NaN;
    let grouped: ReturnType<typeof groupStops> = { singles: [], clusters: [] };
    let platforms: ReturnType<typeof separateStopPlatforms> = new Map();
    const drawnStops = new Set<number>();
    const drawnClusters = new Set<number>();

    const addVisibleStops = () => {
      const bounds = instance.getBounds().pad(0.4);
      for (const stop of grouped.singles) {
        if (drawnStops.has(stop.id)) continue;
        if (
          stop.id !== selectedStop?.id &&
          !bounds.contains(platforms.get(stop.id) ?? stop.position)
        )
          continue;
        drawnStops.add(stop.id);
        const position = platforms.get(stop.id);
        const muted = Boolean(selectedStop && selectedStop.id !== stop.id);
        if (position) {
          L.polyline([stop.position, position], {
            color: "#304766",
            weight: 1,
            opacity: muted ? 0.28 : 0.75,
            interactive: false,
            className: "stop-platform-connector",
          }).addTo(stationLayer);
        }
        stopMarker(
          stop,
          selectedStop?.id === stop.id,
          muted,
          displayLayer === "stop"
            ? (stopRates.get(stop.id) ?? null)
            : undefined,
          position,
        )
          .on("click", () => onSelect("stop", String(stop.id)))
          .addTo(stationLayer);
      }
      for (const cluster of grouped.clusters) {
        const key = cluster.stops[0].id;
        if (drawnClusters.has(key) || !bounds.contains(cluster.position))
          continue;
        drawnClusters.add(key);
        stopClusterMarker(instance, cluster, Boolean(selectedStop)).addTo(
          stationLayer,
        );
      }
    };

    const refreshStops = () => {
      const nextZoom = instance.getZoom();
      if (zoom !== nextZoom) {
        zoom = nextZoom;
        grouped = groupStops(instance, visibleStops, selectedStop?.id);
        platforms = separateStopPlatforms(instance, grouped.singles, 29);
        stationLayer.clearLayers();
        drawnStops.clear();
        drawnClusters.clear();
      }
      // На панорамировании только ДОБАВЛЯЕМ новые остановки: уже нарисованные
      // не удаляем и не пересоздаём, поэтому перетаскивание карты не тормозит.
      addVisibleStops();
    };

    refreshDirection();
    refreshStops();
    if (selectedRoute && displayLayer !== "stop")
      instance.on("zoomend", refreshDirection);
    instance.on("moveend", refreshStops);
    return () => {
      instance.off("zoomend", refreshDirection);
      instance.off("moveend", refreshStops);
    };
  }, [
    map,
    network,
    selectedRoute,
    selectedDirection,
    selectedStop,
    displayLayer,
    routeRates,
    stopRates,
    onSelect,
    routes,
    visibleStops,
    drawAll,
  ]);
}
