import type { MapRoute } from "../transport/model";

/**
 * Маршруты, которые проходят через указанную остановку.
 *
 * Если связи «маршрут → остановки» ещё не загружены (`stopIds === null`
 * у всех маршрутов), возвращаются все маршруты, чтобы список не пропадал
 * на время загрузки данных.
 */
export function routesServingStop(
  routes: readonly MapRoute[],
  stopId?: number | null,
): MapRoute[] {
  if (stopId == null) return [...routes];
  if (!routes.some((route) => route.stopIds !== null)) return [...routes];
  return routes.filter((route) => route.stopIds?.includes(stopId));
}
