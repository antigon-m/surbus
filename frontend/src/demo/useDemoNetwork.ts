import { useEffect, useState } from "react";
import { buildNetwork } from "../transport/buildNetwork";
import {
  toRouteGeometry,
  toRoutes,
  toStops,
  type Route,
  type RouteDetails,
  type Station,
} from "../transport/catalog";
import type { MapNetwork } from "../transport/model";

interface NetworkSnapshot {
  routes: Route[];
  stations: Station[];
  details: RouteDetails[];
}

const emptyNetwork: MapNetwork = { routes: [], stops: [] };

export function useDemoNetwork(enabled: boolean) {
  const [result, setResult] = useState<{
    network?: MapNetwork;
    error?: string;
  }>();

  useEffect(() => {
    if (!enabled) return;
    const controller = new AbortController();
    const { signal } = controller;

    async function load() {
      try {
        const response = await fetch(
          `${import.meta.env.BASE_URL}demo/network.json`,
          { signal },
        );
        if (!response.ok) throw new Error(`HTTP ${response.status}`);
        const { routes, stations, details } =
          (await response.json()) as NetworkSnapshot;
        signal.throwIfAborted();
        setResult({
          network: buildNetwork(
            toStops(stations),
            toRoutes(routes),
            Object.fromEntries(
              details.map((detail) => [
                detail.id,
                { data: toRouteGeometry(detail) },
              ]),
            ),
          ),
        });
      } catch (error) {
        if (!signal.aborted) {
          setResult({
            error: error instanceof Error ? error.message : "Ошибка загрузки",
          });
        }
      }
    }

    void load();
    return () => controller.abort();
  }, [enabled]);

  return {
    network: result?.network ?? emptyNetwork,
    loading: enabled && !result,
    error: result?.error,
  };
}
