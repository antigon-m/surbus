import { useEffect, useMemo, useRef, useState } from "react";
import type { LatLngTuple } from "leaflet";
import type { MapNetwork, MapRoute, MapStop } from "./mapNetwork";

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

type Result<T> = { data: T; error?: never } | { data?: never; error: string };

const colors = [
  "#2563eb",
  "#7845c3",
  "#c55e25",
  "#078b76",
  "#c24b83",
  "#507c27",
];

export async function get(path: string, signal: AbortSignal): Promise<unknown> {
  // Let Strict Mode cancel its first effect before it reaches the network.
  await Promise.resolve();
  signal.throwIfAborted();
  const response = await fetch(`/api/v1${path}`, {
    method: "GET",
    cache: "no-store",
    signal,
    headers: { Accept: "application/json" },
  });
  if (!response.ok) throw new Error(`HTTP ${response.status}`);
  return response.json();
}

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

async function getRoute(routeId: number, signal: AbortSignal) {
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

function stopKey({ name, position }: MapStop) {
  return `${name.toLowerCase().trim().replace(/\s+/g, " ")}:${position.join(",")}`;
}

function uncataloguedId(key: string) {
  let hash = 2166136261;
  for (const char of key) hash = Math.imul(hash ^ char.charCodeAt(0), 16777619);
  return -(1 + (hash >>> 0));
}

function load<T>(
  request: (signal: AbortSignal) => Promise<T>,
  finish: (result: Result<T>) => void,
) {
  const controller = new AbortController();
  const timeout = AbortSignal.timeout(12000);
  const signal = AbortSignal.any([controller.signal, timeout]);
  void request(signal).then(
    (data) => {
      if (!controller.signal.aborted) finish({ data });
    },
    (error: unknown) => {
      if (controller.signal.aborted) return;
      finish({
        error: timeout.aborted
          ? "Превышено время ожидания"
          : error instanceof Error
            ? error.message
            : "Ошибка соединения",
      });
    },
  );
  return () => controller.abort();
}

function loadStations(signal: AbortSignal) {
  return getList<Station>("/stations", signal).then(toStops);
}

function loadRoutes(signal: AbortSignal) {
  return getList<Route>("/routes", signal).then(toRoutes);
}

function useCatalog<T>(
  enabled: boolean,
  request: (signal: AbortSignal) => Promise<T[]>,
) {
  const [attempt, setAttempt] = useState(0);
  const [result, setResult] = useState<Result<T[]>>();
  useEffect(() => {
    if (enabled) return load(request, setResult);
  }, [enabled, request, attempt]);

  function retry() {
    if (result?.data?.length) return;
    setResult(undefined);
    setAttempt((current) => current + 1);
  }
  return { result, retry };
}

export function useTransportApi(
  enabled: boolean,
  routeId: string,
  loadAll: boolean,
) {
  const { result: stations, retry: retryStations } = useCatalog(
    enabled,
    loadStations,
  );
  const { result: routes, retry: retryRoutes } = useCatalog(
    enabled,
    loadRoutes,
  );
  type Details = Record<string, Result<Awaited<ReturnType<typeof getRoute>>>>;
  const cache = useRef<Details>({});
  const [details, setDetails] = useState<Details>({});
  const [detailAttempt, setDetailAttempt] = useState(0);
  const selectedDetails = details[routeId];
  const routeList = routes?.data;
  const requestedRoute = loadAll ? "" : routeId;

  useEffect(() => {
    if (!enabled || !routeList || (!loadAll && !requestedRoute)) return;
    const controller = new AbortController();
    const { signal } = controller;
    const ids = routeList
      .filter(({ id }) => loadAll || String(id) === requestedRoute)
      .map(({ id }) => id)
      .filter((id) => !cache.current[id]);

    async function loadBatch() {
      for (let start = 0; start < ids.length && !signal.aborted; start += 5) {
        const results = await Promise.all(
          ids.slice(start, start + 5).map(async (id) => {
            try {
              const data = await getRoute(
                id,
                AbortSignal.any([signal, AbortSignal.timeout(12000)]),
              );
              return [id, { data }] as const;
            } catch (error) {
              return [
                id,
                {
                  error:
                    error instanceof Error
                      ? error.message
                      : "Ошибка соединения",
                },
              ] as const;
            }
          }),
        );
        if (signal.aborted) return;
        cache.current = { ...cache.current, ...Object.fromEntries(results) };
        setDetails(cache.current);
      }
    }
    void loadBatch();
    return () => controller.abort();
  }, [enabled, routeList, requestedRoute, loadAll, detailAttempt]);

  const network = useMemo<MapNetwork>(() => {
    const stopMap = new Map<string, MapStop>();
    for (const stop of stations?.data ?? []) {
      const key = stopKey(stop);
      if (!stopMap.has(key)) stopMap.set(key, stop);
    }
    const mapRoutes = (routeList ?? []).map((route) => {
      const data = details[route.id]?.data;
      if (!data) return route;
      const stopIds = new Set<number>();
      for (const stop of data.stops) {
        const key = stopKey(stop);
        let canonical = stopMap.get(key);
        if (!canonical) {
          canonical = { ...stop, id: uncataloguedId(key) };
          stopMap.set(key, canonical);
        }
        stopIds.add(canonical.id);
      }
      return { ...route, stopIds: [...stopIds], paths: data.paths };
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
  }, [stations, routeList, details]);

  const pending = loadAll
    ? (routeList ?? []).filter(({ id }) => !details[id]).length
    : 0;
  const failed = loadAll
    ? (routeList ?? []).filter(({ id }) => details[id]?.error).length
    : 0;

  function retryCatalog() {
    retryStations();
    retryRoutes();
  }

  function retryRoute() {
    const remaining = { ...cache.current };
    for (const id of Object.keys(remaining)) {
      if ((loadAll || id === routeId) && remaining[id].error)
        delete remaining[id];
    }
    cache.current = remaining;
    setDetails(remaining);
    setDetailAttempt((attempt) => attempt + 1);
  }

  return {
    network,
    stations,
    routes,
    selectedDetails,
    pending,
    failed,
    retryCatalog,
    retryRoute,
  };
}
