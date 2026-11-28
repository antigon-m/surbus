import L from "leaflet";
import { percent } from "../analytics/format";
import { heatLevel } from "../analytics/metrics";
import type { MapStop } from "../transport/model";
import { heatTones } from "./heatTones";
import type { StopCluster } from "./stopClustering";

export function stopMarker(
  stop: MapStop,
  active: boolean,
  muted: boolean,
  rate?: number | null,
  position: L.LatLngExpression = stop.position,
) {
  const sign = document.createElement("span");
  sign.className = `stop-marker-sign${active ? " is-active" : ""}`;
  const glyph = document.createElement("span");
  glyph.className = "bus-glyph";
  sign.append(glyph);
  sign.setAttribute("aria-hidden", "true");
  if (rate !== undefined)
    sign.style.setProperty("--stop-color", heatTones[heatLevel(rate)].color);

  const stopLabel = stop.label ?? stop.name;
  const title = `Остановка «${stopLabel}»`;
  const label = document.createElement("span");
  label.textContent =
    rate === undefined
      ? stopLabel
      : `${stopLabel} · ${rate === null ? "нет данных" : `${percent(rate)} в графике`}`;
  const marker = L.marker(position, {
    icon: L.divIcon({
      className: `stop-marker${muted ? " is-muted" : ""}`,
      html: sign,
      iconSize: [28, 30],
      iconAnchor: [14, 27],
    }),
    title: rate === undefined ? title : label.textContent,
    zIndexOffset: active ? 1000 : muted ? -200 : 0,
  }).bindTooltip(label, {
    direction: "top",
    offset: [0, -28],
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

export function stopClusterMarker(
  map: L.Map,
  { position, stops }: StopCluster,
  muted: boolean,
) {
  const bounds = L.latLngBounds(stops.map(({ position }) => position));
  const count = document.createElement("span");
  count.className = "stop-cluster-count";
  count.textContent = String(stops.length);
  count.setAttribute("aria-hidden", "true");
  const title = `Остановок в группе: ${stops.length}. Приблизить карту`;
  const marker = L.marker(position, {
    icon: L.divIcon({
      className: `stop-cluster${muted ? " is-muted" : ""}`,
      html: count,
      iconSize: [40, 40],
      iconAnchor: [20, 20],
    }),
    title,
    zIndexOffset: muted ? -100 : 200,
    bubblingMouseEvents: false,
  });
  marker.on("add", () =>
    marker.getElement()?.setAttribute("aria-label", title),
  );
  return marker.on("click", () =>
    map.fitBounds(bounds, {
      maxZoom: Math.min(map.getMaxZoom(), map.getZoom() + 2),
      padding: [36, 50],
      animate: false,
    }),
  );
}
