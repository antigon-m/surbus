import { useMemo } from "react";
import { months } from "../demo/months";
import type { MapRoute } from "../transport/model";
import { dateLabel, dayParts } from "./calendar";
import { mapRates, noMapRates } from "./mapRates";
import { periodDays, tripFilter, type Period } from "./period";

export function usePunctuality({
  mapRoutes,
  showHeat,
  statsLoading,
  monthId,
  dayType,
  partId,
  routeId,
  stopId,
}: Period & {
  mapRoutes: MapRoute[];
  showHeat: boolean;
  statsLoading: boolean;
  monthId: string;
  routeId: string;
  stopId: string;
}) {
  const days = useMemo(() => periodDays(monthId, dayType), [monthId, dayType]);
  const monthLabel = dateLabel(monthId, 1, {
    month: "long",
    year: "numeric",
  }).replace(/\sг\.$/, "");
  const part = dayParts.find(({ id }) => id === partId);
  const hourRange = part ?? { start: 6, end: 24 };
  const hasStatistics = showHeat && !statsLoading;
  const rates = useMemo(() => {
    if (!hasStatistics) return noMapRates;
    const index = months.findIndex(({ id }) => id === monthId);
    if (index < 0) return noMapRates;
    return mapRates(
      months[index],
      index,
      mapRoutes,
      tripFilter(monthId, { dayType, partId }, routeId, stopId),
    );
  }, [hasStatistics, monthId, mapRoutes, dayType, partId, routeId, stopId]);
  const periodLabel = [
    monthLabel,
    dayType === "weekdays" ? "будни" : dayType === "weekends" ? "выходные" : "",
    part?.label,
  ]
    .filter(Boolean)
    .join(" · ");

  return { days, hourRange, periodLabel, hasStatistics, ...rates };
}

export type PunctualityData = ReturnType<typeof usePunctuality>;
