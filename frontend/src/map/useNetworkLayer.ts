import { useEffect, type RefObject } from "react";
import L from "leaflet";
import { percent } from "../analytics/format";
import { heatLevel } from "../analytics/metrics";
import type { Group } from "../analytics/model";
import type { MapRoute, MapStop } from "../transport/model";
import { heatTones } from "./heatTones";
import type { MapLayer } from "./types";

function stopMarker(
  stop: MapStop,
  active: boolean,
  muted: boolean,
  rate?: number | null,
) {
  const dot = document.createElement("span");
  const label = document.createElement("span");
  const stopLabel = stop.label ?? stop.name;
  const title = `Остановка «${stopLabel}»`;
  if (rate === undefined) {
    dot.className = `stop-marker-dot${active ? " is-active" : ""}`;
    label.textContent = stopLabel;
  } else {
    dot.className = `stop-heat-dot${active ? " is-active" : ""}`;
    dot.style.setProperty("--heat-color", heatTones[heatLevel(rate)].color);
    dot.textContent = percent(rate);
    label.textContent = `${stopLabel}: ${rate === null ? "нет данных" : `${percent(rate)} в графике`}`;
  }
  const marker = L.marker(stop.position, {
    icon: L.divIcon({
      className: `stop-marker${muted ? " is-muted" : ""}`,
      html: dot,
      iconSize: rate === undefined ? [27, 27] : [50, 50],
      iconAnchor: rate === undefined ? [13, 13] : [25, 25],
    }),
    title: rate === undefined ? title : label.textContent,
    alt: title,
    zIndexOffset: active ? 1000 : muted ? -200 : 0,
  }).bindTooltip(label, {
    direction: "top",
    offset: [0, rate === undefined ? -12 : -23],
    className: "stop-tooltip",
    permanent: active,
  });
  marker.on("add", () => {
    marker
      .getElement()
      ?.setAttribute(
        "aria-label",
        rate === undefined ? title : label.textContent,
      );
  });
  return marker;
}

export function useNetworkLayer({
  network,
  selectedRoute,
  selectedStop,
  displayLayer,
  routeRates,
  stopRates,
  onSelect,
  routes,
  visibleStops,
  drawAll,
}: {
  network: RefObject<L.LayerGroup | null>;
  selectedRoute?: MapRoute;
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
    const layer = network.current;
    if (!layer) return;
    layer.clearLayers();

    const ordered = selectedRoute
      ? [...routes.filter(({ id }) => id !== selectedRoute.id), selectedRoute]
      : routes;
    for (const route of ordered) {
      const { color: routeColor, paths } = route;
      if (!paths.length || (!drawAll && route.id !== selectedRoute?.id))
        continue;
      const anchor = route.label ?? paths[0][Math.floor(paths[0].length / 2)];
      const rate = routeRates.get(route.id) ?? null;
      const color =
        displayLayer === "route"
          ? heatTones[heatLevel(rate)].color
          : routeColor;
      const active = selectedRoute?.id === route.id;
      const muted =
        Boolean(selectedRoute && !active) ||
        Boolean(
          selectedStop &&
          route.stopIds &&
          !route.stopIds.includes(selectedStop.id),
        );
      const width =
        displayLayer === "route" ? (active ? 9 : 7) : active ? 6 : 4;
      L.polyline(paths, {
        color: "#fff",
        weight: width + 3,
        opacity: muted || displayLayer === "stop" ? 0.28 : 0.95,
        interactive: false,
      }).addTo(layer);
      L.polyline(paths, {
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

    for (const stop of visibleStops) {
      stopMarker(
        stop,
        selectedStop?.id === stop.id,
        Boolean(selectedStop && selectedStop.id !== stop.id),
        displayLayer === "stop" ? (stopRates.get(stop.id) ?? null) : undefined,
      )
        .on("click", () => onSelect("stop", String(stop.id)))
        .addTo(layer);
    }
  }, [
    network,
    selectedRoute,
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
