import { get } from "../transport/http";
import type { Trip } from "./model";
import type { AnalyticsReport } from "./report";

/**
 * Источник статистики.
 *
 * `real` — накопленные GPS-наблюдения портала (обычный режим работы),
 * `demo` — демонстрационные данные, которые включаются только явным
 * переключателем режима или `VITE_ANALYTICS_SOURCE=demo`.
 */
export type AnalyticsSource = "real" | "demo";

const preference = import.meta.env.VITE_ANALYTICS_SOURCE;

/**
 * Выбор источника из переменной окружения.
 *
 * Демо включается строго значением `demo`; любое другое значение (включая
 * устаревшее `auto`) означает обычный режим с реальными данными.
 */
export const analyticsSourcePreference: AnalyticsSource =
  preference === "demo" ? "demo" : "real";

export interface AnalyticsQuery {
  month: string;
  dayType: string;
  partId: string;
  routeId: string;
  stopId: string;
  subrouteId: string;
}

/** Формат выгрузки отчёта. */
export type ExportFormat = "csv" | "xlsx";

interface RealCounts {
  count: number;
  rate: number | null;
  score: number | null;
  average: number | null;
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

/** Числовой идентификатор: нечисловые fallback-значения направления не отправляем. */
function numericId(value: string) {
  return /^\d+$/.test(value) ? value : "";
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
    subrouteId: numericId(params.subrouteId),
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
    subrouteId: numericId(params.subrouteId),
  });
  const payload = (await get(
    `/analytics/trips?${search}`,
    AbortSignal.timeout(12000),
  )) as RealTrips;
  return payload.trips;
}

/**
 * Ссылка на выгрузку отчёта с текущими фильтрами панели.
 *
 * Адрес ведёт прямо на REST-эндпоинт: nginx отдаёт файл с заголовком
 * `Content-Disposition`, поэтому браузер скачивает его без запроса через JS.
 */
export function exportHref(
  format: ExportFormat,
  params: AnalyticsQuery,
): string {
  const search = queryString({
    month: params.month,
    dayType: params.dayType,
    partId: params.partId,
    routeId: params.routeId,
    stopId: params.stopId,
    subrouteId: numericId(params.subrouteId),
  });
  return `/api/v1/analytics/export.${format}?${search}`;
}

/** Сверка одного живого прогноза с плановым временем. */
export interface RealtimeItem {
  stationId: number;
  routeId: number;
  routeNumber: string;
  subrouteId: number;
  deviceCode: string;
  whereGo: string;
  predictedAt: string;
  arrivalInSec: number;
  plan: number | null;
  deviation: number | null;
  status: string | null;
  updatedAt: string;
}

/** Результат сверки живых прогнозов с расписанием. */
export interface RealtimeResult {
  source: string;
  available: boolean;
  generatedAt: string;
  windowMinutes: number;
  forecasts: number;
  stale: number;
  items: RealtimeItem[];
}

/** Загрузить сверку свежих прогнозов портала с расписанием. */
export async function fetchRealtime(
  routeId: string,
  signal: AbortSignal,
): Promise<RealtimeResult> {
  const search = queryString({
    routeId,
    windowMinutes: 30,
    limit: 500,
  });
  return (await get(`/analytics/realtime?${search}`, signal)) as RealtimeResult;
}
