import { useMemo } from "react";
import { months, type DemoMonth } from "../demo/months";
import { makeNetworkTrips } from "../demo/trips";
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

function filterPeriod(
  trips: Trip[],
  month: DemoMonth,
  dayType: string,
  partId: string,
) {
  if (!dayType && !partId) return trips;
  const part = dayParts.find(({ id }) => id === partId);
  const days = new Set(
    monthDays(month.id).filter((day) => matchesDay(month.id, day, dayType)),
  );
  return trips.filter(
    ({ day, plan }) =>
      days.has(day) &&
      (!part || (plan >= part.start * 60 && plan < part.end * 60)),
  );
}

function filterScope(trips: Trip[], routeId: string, stopId: string) {
  if (!routeId && !stopId) return trips;
  const route = Number(routeId);
  const stop = Number(stopId);
  return trips.filter(
    (trip) =>
      (!routeId || trip.route === route) && (!stopId || trip.stop === stop),
  );
}

const noTrips: Trip[] = [];

export function usePunctuality({
  mapRoutes,
  showStatistics,
  showTrend,
  statsLoading,
  monthId,
  dayType,
  partId,
  routeId,
  stopId,
}: {
  mapRoutes: MapRoute[];
  showStatistics: boolean;
  showTrend: boolean;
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
  const hasStatistics = showStatistics && !statsLoading;
  const networkTrips = useMemo(() => {
    if (!hasStatistics) return noTrips;
    const index = months.findIndex(({ id }) => id === monthId);
    if (index < 0) return noTrips;
    return filterPeriod(
      makeNetworkTrips(months[index], index, mapRoutes),
      months[index],
      dayType,
      partId,
    );
  }, [hasStatistics, monthId, mapRoutes, dayType, partId]);
  const trips = useMemo(
    () => filterScope(networkTrips, routeId, stopId),
    [networkTrips, routeId, stopId],
  );
  const monthData = useMemo(() => {
    if (!hasStatistics || !showTrend) return [];
    const scopedRoutes = mapRoutes.filter(
      ({ id, stopIds }) =>
        (!routeId || id === Number(routeId)) &&
        (!stopId || stopIds?.includes(Number(stopId))),
    );
    return months.map((month, index) => {
      const monthTrips = filterScope(
        filterPeriod(
          makeNetworkTrips(month, index, scopedRoutes),
          month,
          dayType,
          partId,
        ),
        routeId,
        stopId,
      );
      return { ...month, rate: summarize(monthTrips).rate };
    });
  }, [hasStatistics, showTrend, mapRoutes, routeId, stopId, dayType, partId]);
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
    hasStatistics,
  };
}

export type PunctualityData = ReturnType<typeof usePunctuality>;
