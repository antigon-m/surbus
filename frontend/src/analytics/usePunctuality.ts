import { useMemo } from "react";
import { months } from "../demo/months";
import { demoTrips, makeNetworkTrips } from "../demo/trips";
import type { MapRoute } from "../transport/model";
import { dateLabel, dayDate, dayParts, monthDays } from "./calendar";
import { summarize } from "./metrics";
import type { Trip } from "./model";

function matchesDay(month: string, day: number, dayType: string) {
  if (!dayType) return true;
  const weekday = dayDate(month, day).getUTCDay();
  const weekend = weekday === 0 || weekday === 6;
  return dayType === "weekends" ? weekend : !weekend;
}

const noTrips: Trip[] = [];

export function usePunctuality({
  demo,
  mapRoutes,
  showStatistics,
  statsLoading,
  monthId,
  dayType,
  partId,
  routeId,
  stopId,
}: {
  demo: boolean;
  mapRoutes: MapRoute[];
  showStatistics: boolean;
  statsLoading: boolean;
  monthId: string;
  dayType: string;
  partId: string;
  routeId: string;
  stopId: string;
}) {
  const days = monthDays(monthId).filter((day) =>
    matchesDay(monthId, day, dayType),
  );
  const monthLabel = dateLabel(monthId, 1, {
    month: "long",
    year: "numeric",
  }).replace(/\sг\.$/, "");
  const hourRange = dayParts.find(({ id }) => id === partId) ?? {
    start: 6,
    end: 24,
  };
  const sourceData = useMemo(() => {
    if (demo) return demoTrips;
    if (!showStatistics || statsLoading) return undefined;
    return new Map(
      months.map((month, index) => [
        month.id,
        makeNetworkTrips(month, index, mapRoutes),
      ]),
    );
  }, [demo, mapRoutes, showStatistics, statsLoading]);
  const networkData = useMemo(
    () =>
      (sourceData ? months : []).map((month) => {
        const part = dayParts.find(({ id }) => id === partId);
        const eligibleDays = new Set(
          monthDays(month.id).filter((day) =>
            matchesDay(month.id, day, dayType),
          ),
        );
        const trips = (sourceData?.get(month.id) ?? []).filter(
          (trip) =>
            eligibleDays.has(trip.day) &&
            (!part ||
              (trip.plan >= part.start * 60 && trip.plan < part.end * 60)),
        );
        return { ...month, trips };
      }),
    [sourceData, dayType, partId],
  );
  const monthData = useMemo(
    () =>
      networkData.map((month) => {
        const trips = month.trips.filter(
          (trip) =>
            (!routeId || trip.route === Number(routeId)) &&
            (!stopId || trip.stop === Number(stopId)),
        );
        return { ...month, trips, rate: summarize(trips).rate };
      }),
    [networkData, routeId, stopId],
  );
  const trips = monthData.find(({ id }) => id === monthId)?.trips ?? noTrips;
  const networkTrips =
    networkData.find(({ id }) => id === monthId)?.trips ?? noTrips;
  const periodLabel = [
    monthLabel,
    dayType === "weekdays" ? "будни" : dayType === "weekends" ? "выходные" : "",
    partId ? dayParts.find(({ id }) => id === partId)?.label : "",
  ]
    .filter(Boolean)
    .join(" · ");

  return {
    days,
    hourRange,
    monthData,
    trips,
    networkTrips,
    periodLabel,
    hasStatistics: Boolean(sourceData),
  };
}

export type PunctualityData = ReturnType<typeof usePunctuality>;
