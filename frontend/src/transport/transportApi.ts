import { get } from "./http";
import type { RouteGeometry } from "./model";
import {
  toRouteGeometry,
  toRoutes,
  toStops,
  type Route,
  type RouteDetails,
  type Station,
} from "./catalog";

async function getList<T>(path: string, signal: AbortSignal): Promise<T[]> {
  const payload = await get(path, signal);
  if (!Array.isArray(payload)) throw new Error("Неожиданный ответ API");
  return payload;
}

export async function getRoute(
  routeId: number,
  signal: AbortSignal,
): Promise<RouteGeometry> {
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
  return toRouteGeometry(detail);
}

export function loadStations(signal: AbortSignal) {
  return getList<Station>("/stations", signal).then(toStops);
}

export function loadRoutes(signal: AbortSignal) {
  return getList<Route>("/routes", signal).then(toRoutes);
}
