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

/**
 * Загрузить геометрию всех маршрутов одним запросом.
 *
 * Пакетный ответ `/api/v1/routes/geometry` заменяет десятки отдельных
 * запросов `/routes/{id}`: схема движения и статистика нуждаются в геометрии
 * всех маршрутов сразу. Возвращается карта «id маршрута → геометрия».
 */
export async function loadRouteGeometries(
  signal: AbortSignal,
): Promise<Map<number, RouteGeometry>> {
  const payload = await get("/routes/geometry", signal);
  if (!Array.isArray(payload)) throw new Error("Неожиданный ответ API");
  const geometries = new Map<number, RouteGeometry>();
  for (const detail of payload as RouteDetails[]) {
    if (typeof detail.id === "number")
      geometries.set(detail.id, toRouteGeometry(detail));
  }
  return geometries;
}
