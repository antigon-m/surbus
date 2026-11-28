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
    const instance = map.current;
    const layer = network.current;
    if (!instance || !layer) return;
    const draw = () => {
      layer.clearLayers();

      const ordered = selectedRoute
        ? [...routes.filter(({ id }) => id !== selectedRoute.id), selectedRoute]
        : routes;
      for (const route of ordered) {
        const active = selectedRoute?.id === route.id;
        const directions =
          active && selectedDirection ? [selectedDirection] : route.directions;
        const paths = directions
          .map(({ path }) => path)
          .filter((path) => path.length > 1);
        const routeColor = route.color;
        if (!paths.length || (!drawAll && route.id !== selectedRoute?.id))
          continue;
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
        }).addTo(layer);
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
          .addTo(layer);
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
          }).addTo(layer);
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
          }).addTo(layer);
        }
      }

      const { singles, clusters } = groupStops(
        instance,
        visibleStops,
        selectedStop?.id,
      );
      const platforms = separateStopPlatforms(instance, singles, 29);
      for (const stop of singles) {
        const position = platforms.get(stop.id);
        const muted = Boolean(selectedStop && selectedStop.id !== stop.id);
        if (position) {
          L.polyline([stop.position, position], {
            color: "#304766",
            weight: 1,
            opacity: muted ? 0.28 : 0.75,
            interactive: false,
            className: "stop-platform-connector",
          }).addTo(layer);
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
          .addTo(layer);
      }
      for (const cluster of clusters) {
        stopClusterMarker(instance, cluster, Boolean(selectedStop)).addTo(
          layer,
        );
      }
    };
    draw();
    instance.on("zoomend", draw);
    return () => {
      instance.off("zoomend", draw);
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
