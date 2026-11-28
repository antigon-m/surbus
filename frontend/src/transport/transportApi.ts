import type { LatLngTuple } from "leaflet";
import type { MapRoute, MapStop } from "./model";
import { get } from "./http";

interface Point {
  lat: number;
  lng: number;
}
interface Station extends Point {
  id: number;
  name: string;
  description?: string | null;
}
interface Route {
  id: number;
  name: string;
  number: string;
}
interface RouteDetails {
  id: number;
  subroutes?: { points?: Point[]; stations?: Station[] }[];
}

const colors = [
  "#2563eb",
  "#7845c3",
  "#c55e25",
  "#078b76",
  "#c24b83",
  "#507c27",
];

async function getList<T>(path: string, signal: AbortSignal): Promise<T[]> {
  const payload = await get(path, signal);
  if (!Array.isArray(payload)) throw new Error("Неожиданный ответ API");
  return payload;
}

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

function toStops(stations: Station[]): MapStop[] {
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

function toRoutes(routes: Route[]): MapRoute[] {
  return routes.map((route) => ({
    id: route.id,
    number: route.number,
    name: route.name,
    color: colors[Math.abs(route.id) % colors.length],
    stopIds: null,
    paths: [],
  }));
}

export async function getRoute(routeId: number, signal: AbortSignal) {
  const detail = (await get(
    `/routes/${routeId}`,
    signal,
  )) as RouteDetails | null;
  if (
    detail?.id !== routeId ||
    (detail.subroutes !== undefined && !Array.isArray(detail.subroutes))
  ) {
    throw new Error("Неожиданный ответ API");
  }
  const subroutes = (detail.subroutes ?? []).filter(
    ({ stations = [] }) => !isDepot(stations[0]) && !isDepot(stations.at(-1)),
  );
  const stations = subroutes
    .flatMap(({ stations = [] }) => stations)
    .filter((station) => !isDepot(station));
  return {
    paths: subroutes
      .map(({ points = [] }) => points.flatMap(toPosition))
      .filter((path) => path.length > 1),
    stops: toStops(stations),
  };
}

export function loadStations(signal: AbortSignal) {
  return getList<Station>("/stations", signal).then(toStops);
}

export function loadRoutes(signal: AbortSignal) {
  return getList<Route>("/routes", signal).then(toRoutes);
}
