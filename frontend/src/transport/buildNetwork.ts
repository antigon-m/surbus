import type { MapNetwork, MapRoute, MapStop, RouteGeometry } from "./model";
import { listedCarrier } from "./carrierDirectory";

function stopKey({ name, position }: MapStop) {
  return `${name.toLowerCase().trim().replace(/\s+/g, " ")}:${position.join(",")}`;
}

function uncataloguedId(key: string) {
  let hash = 2166136261;
  for (const char of key) hash = Math.imul(hash ^ char.charCodeAt(0), 16777619);
  return -(1 + (hash >>> 0));
}

export function buildNetwork(
  stations: MapStop[],
  routes: MapRoute[],
  details: Record<string, { data?: RouteGeometry }>,
): MapNetwork {
  // Station IDs in route details are local to the route.
  const stopMap = new Map<string, MapStop>();
  for (const stop of stations) {
    const key = stopKey(stop);
    if (!stopMap.has(key)) stopMap.set(key, stop);
  }
  const mapRoutes = routes.map((route) => {
    const data = details[route.id]?.data;
    const carrier =
      data?.carrier ?? route.carrier ?? listedCarrier(route.number);
    if (!data) return { ...route, carrier };
    const directions = data.directions.map(({ stops, ...direction }) => {
      const stopIds = stops.map((stop) => {
        const key = stopKey(stop);
        let canonical = stopMap.get(key);
        if (!canonical) {
          canonical = { ...stop, id: uncataloguedId(key) };
          stopMap.set(key, canonical);
        }
        return canonical.id;
      });
      return { ...direction, stopIds: [...new Set(stopIds)] };
    });
    return {
      ...route,
      carrier,
      directions,
      stopIds: [...new Set(directions.flatMap(({ stopIds }) => stopIds))],
    };
  });
  const nameCounts = new Map<string, number>();
  for (const { name } of stopMap.values())
    nameCounts.set(name, (nameCounts.get(name) ?? 0) + 1);
  const labels = new Map<string, number>();
  const mapStops = [...stopMap.values()].map((stop) => {
    const label = stop.direction?.trim()
      ? `${stop.name} · ${stop.direction.trim()}`
      : stop.name;
    labels.set(label, (labels.get(label) ?? 0) + 1);
    return { ...stop, label };
  });
  return {
    routes: mapRoutes,
    stops: mapStops.map((stop) => ({
      ...stop,
      label:
        nameCounts.get(stop.name) === 1
          ? stop.name
          : labels.get(stop.label) === 1 && stop.label !== stop.name
            ? stop.label
            : `${stop.label} · №${Math.abs(stop.id)}`,
    })),
  };
}
