import { dayDate, dayParts, monthDays } from "./calendar";
import type { TripFilter } from "../demo/trips";

export interface Period {
  dayType: string;
  partId: string;
}

export function periodDays(month: string, dayType: string) {
  return monthDays(month).filter((day) => {
    if (!dayType) return true;
    const weekday = dayDate(month, day).getUTCDay();
    const weekend = weekday === 0 || weekday === 6;
    return dayType === "weekends" ? weekend : !weekend;
  });
}

export function tripFilter(
  month: string,
  { dayType, partId }: Period,
  routeId: string,
  stopId: string,
): TripFilter {
  return {
    days: dayType ? new Set(periodDays(month, dayType)) : undefined,
    hours: dayParts.find(({ id }) => id === partId),
    route: routeId ? Number(routeId) : undefined,
    stop: stopId ? Number(stopId) : undefined,
  };
}

export function cellKey(day: number, id: number) {
  return id * 32 + day;
}
