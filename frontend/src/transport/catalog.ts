import type { LatLngTuple } from "leaflet";
import type { MapRoute, MapStop, RouteGeometry } from "./model";
interface Point {
  lat: number;
  lng: number;
}
export interface Station extends Point {
  id: number;
  name: string;
  description?: string | null;
}
export interface Route {
  id: number;
  name: string;
  number: string;
  companyName?: string | null;
}
export interface RouteDetails {
  id: number;
  companyName?: string | null;
  subroutes?: {
    id?: number;
    name?: string;
    points?: Point[];
    stations?: Station[];
  }[];
}

const colors = [
  "#2563eb",
  "#7845c3",
  "#c55e25",
  "#078b76",
  "#c24b83",
  "#507c27",
];

function toPosition(point: Point): LatLngTuple[] {
  const { lat, lng } = point;
  return Number.isFinite(lat) &&
    Math.abs(lat) <= 90 &&
    Number.isFinite(lng) &&
    Math.abs(lng) <= 180
    ? [[lat, lng]]
    : [];
}

function isDepot(station?: Station): boolean {
  if (!station) return false;
  const description = station.description?.toLowerCase().replace(/\s/g, "");
  const name = station.name.trim().toLowerCase();
  return (
    description === "посадки/высадкинет" ||
    name === "спопат (парк)" ||
    name === "стн (парк)"
  );
}

export function toStops(stations: Station[]): MapStop[] {
  return stations
    .filter((station) => !isDepot(station))
    .flatMap((station) =>
      toPosition(station).map((position) => ({
        id: station.id,
        name: station.name,
        position,
        direction: station.description,
      })),
    );
}

export function toRoutes(routes: Route[]): MapRoute[] {
  return routes.map((route) => ({
    id: route.id,
    number: route.number,
    name: route.name,
    color: colors[Math.abs(route.id) % colors.length],
    carrier: route.companyName?.trim() || undefined,
    stopIds: null,
    directions: [],
  }));
}

export function toRouteGeometry(detail: RouteDetails): RouteGeometry {
  const subroutes = (detail.subroutes ?? []).filter(
    ({ stations = [] }) => !isDepot(stations[0]) && !isDepot(stations.at(-1)),
  );
  const directions = subroutes.map(
    ({ id, name, points = [], stations = [] }, index) => {
      const stops = toStops(stations);
      const from = stops[0];
      const to = stops.at(-1);
      let label = name?.trim() || `Направление ${index + 1}`;
      if (from && to && from !== to) {
        label =
          from.name === to.name && String(from.position) === String(to.position)
            ? `Кольцевой · ${from.name}`
            : `${from.name} → ${to.name}`;
      }
      const positions = points.flatMap(toPosition);
      return {
        id: id === undefined ? `direction-${index + 1}` : String(id),
        label,
        path: positions.length > 1 ? positions : [],
        stops,
      };
    },
  );
  return {
    carrier: detail.companyName?.trim() || undefined,
    directions: directions.map((direction) => ({
      ...direction,
      label: directions.some(
        (other) => other !== direction && other.label === direction.label,
      )
        ? `${direction.label} · ${direction.id}`
        : direction.label,
    })),
  };
}
