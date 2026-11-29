import { useMemo } from "react";
import { months } from "../demo/months";
import type { MapRoute } from "../transport/model";
import { dateLabel, dayParts } from "./calendar";
import { mapRates, noMapRates } from "./mapRates";
import { periodDays, tripFilter, type Period } from "./period";
import type { AnalyticsSource } from "./real";
import { useRealAnalytics } from "./useRealAnalytics";

export function usePunctuality({
  mapRoutes,
  showHeat,
  statsLoading,
  monthId,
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
  routeId: string;
  stopId: string;
  directionId: string;
  directionLabel?: string;
  source: AnalyticsSource;
  enabled: boolean;
}) {
  const days = useMemo(() => periodDays(monthId, dayType), [monthId, dayType]);
  const monthLabel = capitalize(
    dateLabel(monthId, 1, {
      month: "long",
      year: "numeric",
    }).replace(/\sг\.$/, ""),
  );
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
    return mapRates(
      months[index],
      index,
      mapRoutes,
      tripFilter(monthId, { dayType, partId }, routeId, stopId),
    );
  }, [
    demoEnabled,
    dataReady,
    monthId,
    mapRoutes,
    dayType,
    partId,
    routeId,
    stopId,
  ]);

  const { routeRates, stopRates } = useMemo(() => {
    if (!realReport) return demoRates;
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
  }, [realReport, demoRates]);

  const hasStatistics =
    showHeat && dataReady && (Boolean(realReport) || demoEnabled);

  const periodLabel = [
    monthLabel,
    dayType === "weekdays" ? "будни" : dayType === "weekends" ? "выходные" : "",
    part?.label,
    directionLabel,
  ]
    .filter(Boolean)
    .join(" · ");

  return {
    days,
    hourRange,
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
