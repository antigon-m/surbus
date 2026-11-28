import { useEffect, useState } from "react";
import { get } from "./http";
import type { VehiclePosition } from "./model";

interface Observation {
  key: number;
  deviceCode: string;
  rnum: string;
  srid?: number;
  lat: number;
  lng: number;
  navTime: string;
}

interface ObservationPosition extends VehiclePosition {
  key: number;
  timestamp: number;
}

const staleAfter = 120_000;
const pollAfter = 10_000;
const pageSize = 300;
const resyncAfter = 60_000;

export function useLiveVehicles(enabled: boolean) {
  const [snapshot, setSnapshot] = useState<{
    vehicles: VehiclePosition[];
    newest: number;
    stale: boolean;
    checkedAt: number;
    error?: string;
  }>();

  useEffect(() => {
    if (!enabled) return;
    const controller = new AbortController();
    let timer: number | undefined;
    let cursor: number | undefined;
    let newest = 0;
    let lastResync = 0;
    let pending = false;
    const latest = new Map<string, ObservationPosition>();
    async function poll() {
      if (pending || controller.signal.aborted) return;
      pending = true;
      window.clearTimeout(timer);
      let delay = pollAfter;
      try {
        const currentCursor = cursor;
        const fullRefresh =
          currentCursor === undefined ||
          (Date.now() - newest > staleAfter &&
            Date.now() - lastResync >= resyncAfter);
        const query = fullRefresh
          ? `sort=key&order=desc&take=${pageSize}`
          : `curk=${currentCursor}&sort=key&order=asc&take=${pageSize}`;
        const payload = (await get(
          `/vehicles-animation?${query}`,
          AbortSignal.any([controller.signal, AbortSignal.timeout(12000)]),
        )) as { anims?: Observation[]; maxkey?: number };
        if (
          !Number.isSafeInteger(payload?.maxkey) ||
          (payload.anims !== undefined && !Array.isArray(payload.anims))
        )
          throw new Error("Неожиданный ответ API");
        const observations = payload.anims ?? [];
        const maxKey = payload.maxkey as number;
        const reset = currentCursor !== undefined && maxKey < currentCursor;
        if (reset) {
          latest.clear();
          newest = 0;
        }
        let lastKey = reset ? 0 : (currentCursor ?? 0);
        for (const item of observations) {
          if (Number.isSafeInteger(item.key))
            lastKey = Math.max(lastKey, item.key);
          const time = item.navTime;
          // Interpret timestamps without an explicit offset as UTC.
          const timestamp =
            typeof time === "string"
              ? Date.parse(
                  /(?:Z|[+-]\d\d:\d\d)$/i.test(time) ? time : `${time}Z`,
                )
              : NaN;
          if (
            !item.deviceCode ||
            !item.rnum ||
            !Number.isFinite(timestamp) ||
            !Number.isFinite(item.lat) ||
            Math.abs(item.lat) > 90 ||
            !Number.isFinite(item.lng) ||
            Math.abs(item.lng) > 180
          )
            continue;
          const previous = latest.get(item.deviceCode);
          if (
            previous &&
            (previous.timestamp > timestamp ||
              (previous.timestamp === timestamp && previous.key >= item.key))
          )
            continue;
          newest = Math.max(newest, timestamp);
          latest.set(item.deviceCode, {
            id: item.deviceCode,
            key: item.key,
            routeNumber: String(item.rnum),
            directionId: item.srid ? String(item.srid) : undefined,
            position: [item.lat, item.lng],
            timestamp,
          });
        }
        const checkedAt = Date.now();
        if (fullRefresh) {
          cursor = Math.max(lastKey, maxKey);
          lastResync = checkedAt;
        } else if (reset) {
          cursor = undefined;
          delay = 0;
        } else {
          cursor = lastKey;
          if (
            observations.length === pageSize &&
            lastKey > (currentCursor ?? 0)
          )
            delay = 0;
        }
        for (const [id, vehicle] of latest) {
          if (newest - vehicle.timestamp >= 5 * 60_000) latest.delete(id);
        }
        if (!controller.signal.aborted)
          setSnapshot({
            newest,
            stale: checkedAt - newest > staleAfter,
            vehicles: Array.from(latest.values()),
            checkedAt,
          });
      } catch (error) {
        if (!controller.signal.aborted)
          setSnapshot((previous) => ({
            vehicles: previous?.vehicles ?? [],
            newest: previous?.newest ?? 0,
            stale: Date.now() - (previous?.newest ?? 0) > staleAfter,
            checkedAt: previous?.checkedAt ?? 0,
            error: error instanceof Error ? error.message : "Ошибка соединения",
          }));
      }
      pending = false;
      if (!controller.signal.aborted) timer = window.setTimeout(poll, delay);
    }
    const refreshVisible = () => {
      if (document.visibilityState === "visible") void poll();
    };
    document.addEventListener("visibilitychange", refreshVisible);
    void poll();
    return () => {
      controller.abort();
      window.clearTimeout(timer);
      document.removeEventListener("visibilitychange", refreshVisible);
    };
  }, [enabled]);

  return {
    vehicles: enabled ? (snapshot?.vehicles ?? []) : [],
    freshest: enabled ? snapshot?.newest : undefined,
    checkedAt: enabled ? snapshot?.checkedAt : undefined,
    stale: snapshot?.stale ?? false,
    loading: enabled && !snapshot,
    error: enabled ? snapshot?.error : undefined,
  };
}

export type LiveVehiclesState = ReturnType<typeof useLiveVehicles>;
