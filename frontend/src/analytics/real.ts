import { get } from "../transport/http";
import type { Trip } from "./model";
import type { AnalyticsReport } from "./report";

/** Источник статистики: авто с демо-фолбэком, только реальные данные или демо. */
export type AnalyticsSource = "auto" | "real" | "demo";

const preference = import.meta.env.VITE_ANALYTICS_SOURCE;

/** Выбор источника из переменной окружения. По умолчанию — `auto`. */
export const analyticsSourcePreference: AnalyticsSource =
  preference === "demo" || preference === "real" ? preference : "auto";

export interface AnalyticsQuery {
  month: string;
  dayType: string;
  partId: string;
  routeId: string;
  stopId: string;
}

interface RealCounts {
  count: number;
  rate: number | null;
  score: number | null;
}

interface RealOverview {
  meta: {
    positions: number;
    visits: number;
    samples: number;
    truncated: boolean;
    defects: AnalyticsReport["defects"];
    planSources: string[];
  };
  points: { month: string; label: string; rate: number | null }[];
  summary: AnalyticsReport["summary"];
  intervals: AnalyticsReport["intervals"];
  ranking: {
    route: Record<string, RealCounts>;
    stop: Record<string, RealCounts>;
  };
  carriers: AnalyticsReport["carriers"];
  cells: {
    route: Record<string, RealCounts>;
    stop: Record<string, RealCounts>;
  };
  hours: Record<string, RealCounts>;
}

interface RealTrips {
  trips: Trip[];
}

export interface RealResult {
  report: AnalyticsReport;
  samples: number;
  positions: number;
  visits: number;
  truncated: boolean;
}

function queryString(params: Record<string, string | number | undefined>) {
  const search = new URLSearchParams();
  for (const [key, value] of Object.entries(params)) {
    if (value === undefined || value === "") continue;
    search.set(key, String(value));
  }
  return search.toString();
}

function countsMap(counts: Record<string, RealCounts>) {
  return new Map(
    Object.entries(counts).map(([key, value]) => [Number(key), value] as const),
  );
}

function toReport(payload: RealOverview): AnalyticsReport {
  return {
    points: payload.points.map((point) => ({
      id: point.month,
      label: point.label,
      // Погода относится к демо-данным; реальный отчёт её не содержит.
      temperature: 0,
      condition: "Без снега",
      variation: 0,
      rate: point.rate,
    })),
    summary: payload.summary,
    intervals: payload.intervals,
    ranking: {
      route: countsMap(payload.ranking.route),
      stop: countsMap(payload.ranking.stop),
    },
    carriers: payload.carriers,
    cells: {
      route: countsMap(payload.cells.route),
      stop: countsMap(payload.cells.stop),
    },
    hours: new Map(
      Object.entries(payload.hours).map(
        ([key, value]) => [Number(key), value] as const,
      ),
    ),
    defects: payload.meta.defects,
    planSources: payload.meta.planSources,
  };
}

/** Загрузить отчёт за месяц по накопленной истории GPS-наблюдений. */
export async function fetchOverview(
  params: AnalyticsQuery,
  signal: AbortSignal,
): Promise<RealResult> {
  const search = queryString({
    month: params.month,
    dayType: params.dayType,
    partId: params.partId,
    routeId: params.routeId,
    stopId: params.stopId,
  });
  const payload = (await get(
    `/analytics/overview?${search}`,
    signal,
  )) as RealOverview;

  return {
    report: toReport(payload),
    samples: payload.meta.samples,
    positions: payload.meta.positions,
    visits: payload.meta.visits,
    truncated: payload.meta.truncated,
  };
}

/** Загрузить детализацию прибытий выбранной ячейки матрицы. */
export async function fetchTrips(
  params: AnalyticsQuery & { day: number; group: "route" | "stop"; id: number },
): Promise<Trip[]> {
  const search = queryString({
    month: params.month,
    day: params.day,
    group: params.group,
    id: params.id,
    dayType: params.dayType,
    partId: params.partId,
    routeId: params.routeId,
    stopId: params.stopId,
  });
  const payload = (await get(
    `/analytics/trips?${search}`,
    AbortSignal.timeout(12000),
  )) as RealTrips;
  return payload.trips;
}
