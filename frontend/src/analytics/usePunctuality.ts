import { useMemo } from "react";
import { months } from "../demo/months";
import type { MapRoute } from "../transport/model";
import { dateIdLabel, dayOfDate, dayParts, monthOfDate } from "./calendar";
import { mapRates, noMapRates } from "./mapRates";
import { periodDays, tripFilter, type Period } from "./period";
import type { AnalyticsSource } from "./real";
import { useRealAnalytics } from "./useRealAnalytics";

export function usePunctuality({
  mapRoutes,
  showHeat,
  statsLoading,
  monthId,
  dateId,
  dayType,
  partId,
  routeId,
  stopId,
  directionId,
  directionLabel,
  source,
  enabled,
}: Period & {
  mapRoutes: MapRoute[];
  showHeat: boolean;
  statsLoading: boolean;
  monthId: string;
  dateId: string;
  routeId: string;
  stopId: string;
  directionId: string;
  directionLabel?: string;
  source: AnalyticsSource;
  enabled: boolean;
}) {
  const days = useMemo(() => periodDays(monthId, dayType), [monthId, dayType]);
  const selectedMonth = monthOfDate(dateId);
  const selectedDay = dayOfDate(dateId);
  const part = dayParts.find(({ id }) => id === partId);
  const hourRange = part ?? { start: 6, end: 24 };
  const dataReady = enabled && !statsLoading;

  const realQuery = useMemo(
    () =>
      dataReady && source === "real"
        ? {
            month: monthId,
            dayType,
            partId,
            routeId,
            stopId,
            subrouteId: directionId,
          }
        : null,
    [dataReady, source, monthId, dayType, partId, routeId, stopId, directionId],
  );
  const real = useRealAnalytics(realQuery);
  const realResult = real.status === "ready" ? real.result : undefined;
  const realHasData = (realResult?.samples ?? 0) > 0;
  const realReport = realHasData ? realResult?.report : undefined;
  // Демо-данные включаются только явным переключателем режима. В обычной
  // работе никакого автоматического подмешивания демо нет: если наблюдений
  // ещё не накоплено, панель честно сообщает об этом.
  const demoEnabled = source === "demo";

  const demoRates = useMemo(() => {
    if (!demoEnabled || !dataReady) return noMapRates;
    const index = months.findIndex(({ id }) => id === monthId);
    if (index < 0) return noMapRates;
    const filter = tripFilter(monthId, { dayType, partId }, routeId, stopId);
    if (selectedMonth === monthId && selectedDay) {
      filter.days = new Set([selectedDay]);
    }
    return mapRates(months[index], index, mapRoutes, filter);
  }, [
    demoEnabled,
    dataReady,
    monthId,
    selectedMonth,
    selectedDay,
    mapRoutes,
    dayType,
    partId,
    routeId,
    stopId,
  ]);

  const { routeRates, stopRates } = useMemo(() => {
    if (!realReport) return demoRates;
    if (selectedMonth === monthId) {
      const routeDayRates = new Map<number, number | null>();
      const stopDayRates = new Map<number, number | null>();
      for (const [key, counts] of realReport.cells.route) {
        if (key % 32 === selectedDay) {
          routeDayRates.set(Math.floor(key / 32), counts.rate);
        }
      }
      for (const [key, counts] of realReport.cells.stop) {
        if (key % 32 === selectedDay) {
          stopDayRates.set(Math.floor(key / 32), counts.rate);
        }
      }
      return { routeRates: routeDayRates, stopRates: stopDayRates };
    }
    return {
      routeRates: new Map(
        Array.from(realReport.ranking.route, ([id, counts]) => [
          id,
          counts.rate,
        ]),
      ),
      stopRates: new Map(
        Array.from(realReport.ranking.stop, ([id, counts]) => [
          id,
          counts.rate,
        ]),
      ),
    };
  }, [realReport, demoRates, monthId, selectedMonth, selectedDay]);

  const hasStatistics =
    showHeat && dataReady && (Boolean(realReport) || demoEnabled);

  const periodLabel = [
    capitalize(dateIdLabel(dateId)),
    dayType === "weekdays" ? "будни" : dayType === "weekends" ? "выходные" : "",
    part?.label,
    directionLabel,
  ]
    .filter(Boolean)
    .join(" · ");

  return {
    days,
    hourRange,
    selectedDay,
    selectedDateLabel: capitalize(dateIdLabel(dateId)),
    periodLabel,
    hasStatistics,
    routeRates,
    stopRates,
    realReport,
    demoEnabled,
    realLoading: real.status === "loading",
    realError: real.status === "error",
    // Накопленные объёмы нужны интерфейсу, чтобы объяснить, почему
    // реального отчёта ещё нет (мало GPS-меток или мало прибытий).
    realSamples: realResult?.samples ?? 0,
    realPositions: realResult?.positions ?? 0,
    realVisits: realResult?.visits ?? 0,
    truncated: realResult?.truncated ?? false,
    // Погода есть только в демо-данных, поэтому график температуры
    // показывается исключительно в демо-режиме.
    weatherAvailable: demoEnabled,
  };
}

export type PunctualityData = ReturnType<typeof usePunctuality>;

/** Сделать первую букву подписи заглавной. */
function capitalize(value: string) {
  return value.charAt(0).toUpperCase() + value.slice(1);
}
