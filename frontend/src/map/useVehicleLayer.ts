import { useEffect, useRef, type RefObject } from "react";
import L from "leaflet";
import type { LiveVehicle } from "../transport/useLiveVehicles";

export function useVehicleLayer(
  map: RefObject<L.Map | null>,
  vehicles: LiveVehicle[],
  staleVehicles: boolean,
) {
  const vehicleMarkers = useRef(
    new Map<string, { marker: L.Marker; badge: HTMLElement }>(),
  );

  useEffect(() => {
    const markers = vehicleMarkers.current;
    return () => {
      for (const { marker } of markers.values()) marker.remove();
      markers.clear();
    };
  }, []);

  useEffect(() => {
    const instance = map.current;
    if (!instance) return;
    const markers = vehicleMarkers.current;
    const seen = new Set<string>();
    for (const vehicle of vehicles) {
      seen.add(vehicle.id);
      let entry = markers.get(vehicle.id);
      if (!entry) {
        const badge = document.createElement("span");
        badge.className = "live-bus-badge";
        const marker = L.marker(vehicle.position, {
          icon: L.divIcon({
            className: "live-bus-marker",
            html: badge,
            iconSize: [56, 28],
            iconAnchor: [28, 14],
          }),
          keyboard: false,
          zIndexOffset: 500,
        }).addTo(instance);
        entry = { marker, badge };
        markers.set(vehicle.id, entry);
      }
      entry.marker.setLatLng(vehicle.position);
      entry.badge.textContent = `🚌 ${vehicle.routeNumber}`;
      entry.badge.classList.toggle("is-stale", staleVehicles);
      entry.marker
        .getElement()
        ?.setAttribute(
          "title",
          `Автобус №${vehicle.routeNumber}${staleVehicles ? " · Последняя известная позиция" : ""}`,
        );
    }
    for (const [id, { marker }] of markers) {
      if (seen.has(id)) continue;
      marker.remove();
      markers.delete(id);
    }
  }, [map, vehicles, staleVehicles]);
}
