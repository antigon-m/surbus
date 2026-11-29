import { useEffect, useRef, type RefObject } from "react";
import L from "leaflet";
import { demoPositions, type DemoFleet } from "../demo/vehicleSimulation";
import type { VehiclePosition } from "../transport/model";

interface VehicleMarker {
  marker: L.Marker;
  badge: HTMLElement;
  number: HTMLElement;
}

function createVehicleMarker(
  map: L.Map,
  position: L.LatLngTuple,
): VehicleMarker {
  const badge = document.createElement("span");
  badge.className = "live-bus-badge";

  const icon = document.createElement("span");
  icon.className = "live-bus-icon";
  icon.setAttribute("aria-hidden", "true");
  const glyph = document.createElement("span");
  glyph.className = "bus-glyph";
  icon.append(glyph);

  const number = document.createElement("span");
  number.className = "live-bus-number";
  badge.append(icon, number);

  const marker = L.marker(position, {
    icon: L.divIcon({
      className: "live-bus-marker",
      html: badge,
      iconSize: [54, 30],
      iconAnchor: [27, 28],
    }),
    keyboard: false,
    zIndexOffset: 500,
  }).addTo(map);
  marker.getElement()?.setAttribute("role", "img");
  return { marker, badge, number };
}

function syncVehicleMarkers(
  map: L.Map,
  markers: Map<string, VehicleMarker>,
  positions: readonly VehiclePosition[],
  routeColors: ReadonlyMap<string, string>,
  staleVehicles: boolean,
  selectedVehicleId: string | null,
  onSelectVehicle: (vehicle: VehiclePosition) => void,
) {
  const seen = new Set<string>();
  for (const vehicle of positions) {
    const [lat, lng] = vehicle.position;
    seen.add(vehicle.id);
    let entry = markers.get(vehicle.id);
    if (!entry) {
      entry = createVehicleMarker(map, [lat, lng]);
      markers.set(vehicle.id, entry);
    }
    entry.marker.off("click");
    entry.marker.on("click", () => onSelectVehicle(vehicle));
    entry.marker.setLatLng([lat, lng]);
    if (entry.number.textContent !== vehicle.routeNumber)
      entry.number.textContent = vehicle.routeNumber;
    entry.badge.style.setProperty(
      "--bus-route-color",
      routeColors.get(vehicle.routeNumber) ?? "",
    );
    entry.badge.classList.toggle("is-stale", staleVehicles);
    entry.badge.classList.toggle(
      "is-selected",
      selectedVehicleId === vehicle.id,
    );
    const element = entry.marker.getElement();
    const label = `Автобус №${vehicle.routeNumber}${staleVehicles ? " · Последняя известная позиция" : ""}`;
    if (element && element.title !== label) {
      element.title = label;
      element.setAttribute("aria-label", label);
    }
  }
  for (const [id, { marker }] of markers) {
    if (seen.has(id)) continue;
    marker.remove();
    markers.delete(id);
  }
}

export function useVehicleLayer(
  map: RefObject<L.Map | null>,
  vehicles: VehiclePosition[],
  routeColors: ReadonlyMap<string, string>,
  staleVehicles: boolean,
  selectedVehicleId: string | null,
  onSelectVehicle: (vehicle: VehiclePosition) => void,
  demoFleet?: DemoFleet,
) {
  const vehicleMarkers = useRef(new Map<string, VehicleMarker>());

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

    if (!demoFleet) {
      syncVehicleMarkers(
        instance,
        markers,
        vehicles,
        routeColors,
        staleVehicles,
        selectedVehicleId,
        onSelectVehicle,
      );
      return;
    }
    const tick = () =>
      syncVehicleMarkers(
        instance,
        markers,
        demoPositions(demoFleet, performance.now() / 1000),
        routeColors,
        false,
        selectedVehicleId,
        onSelectVehicle,
      );
    tick();
    if (!demoFleet.length) return;
    const timer = window.setInterval(tick, 1000);
    return () => window.clearInterval(timer);
  }, [
    map,
    vehicles,
    routeColors,
    staleVehicles,
    selectedVehicleId,
    onSelectVehicle,
    demoFleet,
  ]);
}
