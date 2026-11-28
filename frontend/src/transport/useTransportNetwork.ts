import { useEffect, useMemo, useRef, useState } from "react";
import { buildNetwork } from "./buildNetwork";
import type { RouteGeometry } from "./model";
import {
  getRoute,
  loadRouteGeometries,
  loadRoutes,
  loadStations,
} from "./transportApi";

type Result<T> = { data: T; error?: never } | { data?: never; error: string };
type RouteDetails = Record<string, Result<RouteGeometry>>;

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

export function useTransportNetwork(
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
  const cache = useRef<RouteDetails>({});
  const [details, setDetails] = useState<RouteDetails>({});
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
    if (ids.length === 0) return;

    let index = 0;
    let updateTimer: number | undefined;
    function publish() {
      window.clearTimeout(updateTimer);
      updateTimer = undefined;
      if (!signal.aborted) setDetails(cache.current);
    }
    function schedulePublish() {
      updateTimer ??= window.setTimeout(publish, 120);
    }

    async function loadNext() {
      while (!signal.aborted && index < ids.length) {
        const id = ids[index++];
        let result: Result<RouteGeometry>;
        try {
          const data = await getRoute(
            id,
            AbortSignal.any([signal, AbortSignal.timeout(12000)]),
          );
          result = { data };
        } catch (error) {
          result = {
            error: error instanceof Error ? error.message : "Ошибка соединения",
          };
        }
        if (signal.aborted) return;
        cache.current = { ...cache.current, [id]: result };
        schedulePublish();
      }
    }

    async function loadOneByOne() {
      await Promise.all(
        Array.from({ length: Math.min(8, ids.length) }, loadNext),
      );
      publish();
    }

    /** Скачать все геометрии одним запросом, недостающие — по одному. */
    async function loadBatch() {
      let geometries: Map<number, RouteGeometry>;
      try {
        geometries = await loadRouteGeometries(
          AbortSignal.any([signal, AbortSignal.timeout(20000)]),
        );
      } catch {
        if (!signal.aborted) await loadOneByOne();
        return;
      }
      if (signal.aborted) return;
      const next = { ...cache.current };
      for (const id of ids) {
        const geometry = geometries.get(id);
        if (geometry) next[id] = { data: geometry };
      }
      cache.current = next;
      publish();
      // Маршруты, которых не было в пакетном ответе, догружаем поштучно.
      const missing = ids.filter((id) => !next[id]);
      if (missing.length > 0 && !signal.aborted) {
        index = 0;
        ids.splice(0, ids.length, ...missing);
        await loadOneByOne();
      }
    }

    if (loadAll) void loadBatch();
    else void loadOneByOne();

    return () => {
      controller.abort();
      window.clearTimeout(updateTimer);
    };
  }, [enabled, routeList, requestedRoute, loadAll, detailAttempt]);

  const network = useMemo(
    () => buildNetwork(stations?.data ?? [], routeList ?? [], details),
    [stations, routeList, details],
  );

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

export type TransportNetworkState = ReturnType<typeof useTransportNetwork>;
