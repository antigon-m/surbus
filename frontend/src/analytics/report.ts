import { months } from "../demo/months";
import { visitNetworkTrips, type TripRoute } from "../demo/trips";
import { intervalTolerance, pairedGap, punctualityRate } from "./metrics";
import type { Status } from "./model";
import { cellKey, tripFilter, type Period } from "./period";

export interface ReportInput extends Period {
  routes: (TripRoute & { carrier?: string; number?: string })[];
  monthId: string;
  routeId: string;
  stopId: string;
}

/** Агрегат по маршруту, остановке, дню или часу. */
export interface ReportCounts {
  count: number;
  rate: number | null;
  score: number | null;
  average: number | null;
}

/** Доля опозданий сверх порога. */
export interface ReportTail {
  threshold: number;
  rate: number | null;
}

/**
 * Сводные показатели отчёта.
 *
 * `average` и `median` считаются по всем прибытиям, включая ранние и
 * своевременные; показатели только по опоздавшим — `lateAverage` и
 * `lateMedian`. `missed`, `missing` и `cancelled` определяются только при
 * наличии расписания, иначе равны `null`.
 */
export interface ReportSummary extends ReportCounts {
  average: number | null;
  median: number | null;
  lateAverage: number | null;
  lateMedian: number | null;
  early: number | null;
  earlyRate: number | null;
  missed: number | null;
  missing: number | null;
  cancelled: number | null;
  p90: number | null;
  p95: number | null;
  tails: ReportTail[];
}

/** Регулярность интервалов движения. */
export interface ReportIntervals {
  samples: number;
  rate: number | null;
  paired: number | null;
}

/** Показатели перевозчика и его контакты. */
export interface CarrierStats {
  name: string;
  short?: string | null;
  routes: number;
  routeNumbers: string[];
  count: number;
  rate: number | null;
  score: number | null;
  late: number;
  early: number;
  lateShare: number | null;
  averageDelay: number | null;
  medianDelay: number | null;
  director?: string | null;
  address?: string | null;
  phone?: string | null;
  email?: string | null;
}

/** Рейтинг перевозчиков по убыванию доли опозданий. */
export interface ReportCarriers {
  entries: CarrierStats[];
  unassigned: number;
}

/** Счётчики дефектных GPS-наблюдений. */
export interface ReportDefects {
  bigJump: number;
  stuck: number;
  offRoute: number;
  gpsLoss: number;
}

/** Точка динамики по месяцу. */
export interface ReportPoint {
  id: string;
  label: string;
  temperature: number;
  condition: string;
  variation: number;
  rate: number | null;
}

export interface AnalyticsReport {
  points: ReportPoint[];
  summary: ReportSummary;
  intervals: ReportIntervals;
  ranking: {
    route: Map<number, ReportCounts>;
    stop: Map<number, ReportCounts>;
  };
  carriers: ReportCarriers;
  cells: {
    route: Map<number, ReportCounts>;
    stop: Map<number, ReportCounts>;
  };
  hours: Map<number, ReportCounts>;
  defects: ReportDefects;
  planSources: string[];
}

type Counts = {
  count: number;
  onTime: number;
  overTen: number;
  deviationSum: number;
  deviationCount: number;
};

function emptyCounts(): Counts {
  return {
    count: 0,
    onTime: 0,
    overTen: 0,
    deviationSum: 0,
    deviationCount: 0,
  };
}

interface CarrierTotals {
  name: string;
  routes: Set<string>;
  count: number;
  onTime: number;
  overTen: number;
  late: number;
  early: number;
  deviations: number[];
}

function increment(counts: Counts, status: Status, deviation: number | null) {
  if (status === "missing") return;
  counts.count++;
  if (status === "onTime") counts.onTime++;
  if (status === "late" && deviation !== null && deviation > 10)
    counts.overTen++;
  if (deviation !== null) {
    counts.deviationSum += deviation;
    counts.deviationCount++;
  }
}

function record(
  groups: Map<number, Counts>,
  key: number,
  status: Status,
  deviation: number | null,
) {
  let counts = groups.get(key);
  if (!counts) {
    counts = emptyCounts();
    groups.set(key, counts);
  }
  increment(counts, status, deviation);
}

function readCounts({
  count,
  onTime,
  overTen,
  deviationSum,
  deviationCount,
}: Counts): ReportCounts {
  const rate = punctualityRate(onTime, count);
  return {
    count,
    rate,
    score:
      rate === null
        ? null
        : Math.max(0, Math.round(rate - (overTen / count) * 50)),
    average: deviationCount ? deviationSum / deviationCount : null,
  };
}

function finish(groups: Map<number, Counts>) {
  return new Map(
    Array.from(groups, ([key, counts]) => [key, readCounts(counts)]),
  );
}

function mean(values: number[]): number | null {
  if (!values.length) return null;
  return values.reduce((sum, value) => sum + value, 0) / values.length;
}

function medianOf(sorted: number[]): number | null {
  if (!sorted.length) return null;
  const middle = Math.floor(sorted.length / 2);
  return sorted.length % 2
    ? sorted[middle]
    : (sorted[middle - 1] + sorted[middle]) / 2;
}

function percentile(sorted: number[], ratio: number): number | null {
  if (!sorted.length) return null;
  return sorted[Math.ceil(sorted.length * ratio) - 1];
}

/** Собрать карточку перевозчика из накопленных показателей. */
function carrierEntry(totals: CarrierTotals): CarrierStats {
  const rate = punctualityRate(totals.onTime, totals.count);
  const sorted = [...totals.deviations].sort((a, b) => a - b);
  return {
    name: totals.name,
    short: totals.name,
    routes: totals.routes.size,
    routeNumbers: Array.from(totals.routes).sort(
      (a, b) => Number(a) - Number(b) || a.localeCompare(b, "ru"),
    ),
    count: totals.count,
    rate,
    score:
      rate === null
        ? null
        : Math.max(0, Math.round(rate - (totals.overTen / totals.count) * 50)),
    late: totals.late,
    early: totals.early,
    lateShare: totals.count
      ? Math.round((totals.late / totals.count) * 1000) / 10
      : null,
    averageDelay: mean(totals.deviations),
    medianDelay: medianOf(sorted),
  };
}

export function calculateReport(input: ReportInput): AnalyticsReport {
  const summary: Counts = emptyCounts();
  const routeGroups = new Map<number, Counts>();
  const stopGroups = new Map<number, Counts>();
  const routeCells = new Map<number, Counts>();
  const stopCells = new Map<number, Counts>();
  const hours = new Map<number, Counts>();
  const allDeviations: number[] = [];
  const lateDeviations: number[] = [];
  let missed = 0,
    missing = 0,
    paired = 0,
    early = 0;
  let samples = 0,
    within = 0;
  let previousRoute = NaN,
    previousDay = NaN,
    previousRun = -1;
  let hasMissing = false,
    hasMissed = false,
    hasPaired = false,
    hasTrips = false;
  const previousArrivals = new Map<number, { plan: number; actual: number }>();

  const carrierMeta = new Map(
    input.routes.map(
      ({ id, carrier, number }) => [id, { carrier, number }] as const,
    ),
  );
  const carriers = new Map<string, CarrierTotals>();
  const unassignedRoutes = new Set<number>();

  const points = months.map((month, index) => {
    const filter = tripFilter(month.id, input, input.routeId, input.stopId);
    if (month.id !== input.monthId) {
      const totals: Counts = emptyCounts();
      visitNetworkTrips(
        month,
        index,
        input.routes,
        filter,
        (_day, _route, _stop, _plan, status, deviation) =>
          increment(totals, status, deviation),
      );
      return { ...month, rate: readCounts(totals).rate };
    }

    visitNetworkTrips(
      month,
      index,
      input.routes,
      filter,
      (day, route, stop, plan, status, deviation, run) => {
        hasTrips = true;
        if (previousRoute !== route || previousDay !== day) {
          previousArrivals.clear();
          previousRun = -1;
          previousRoute = route;
          previousDay = day;
        }
        if (previousRun !== run) {
          previousRun = run;
          hasMissing = hasMissed = hasPaired = false;
        }
        if (status === "missing" && !hasMissing) {
          missing++;
          hasMissing = true;
        }
        if (status === "missed" && !hasMissed) {
          missed++;
          hasMissed = true;
        }
        increment(summary, status, deviation);
        record(routeGroups, route, status, deviation);
        record(stopGroups, stop, status, deviation);
        record(routeCells, cellKey(day, route), status, deviation);
        record(stopCells, cellKey(day, stop), status, deviation);
        record(hours, Math.floor(plan / 60), status, deviation);
        if (deviation === null) return;

        allDeviations.push(deviation);
        if (status === "late") lateDeviations.push(deviation);
        if (status === "early") early++;

        const meta = carrierMeta.get(route);
        if (!meta?.carrier) {
          unassignedRoutes.add(route);
        } else {
          let totals = carriers.get(meta.carrier);
          if (!totals) {
            totals = {
              name: meta.carrier,
              routes: new Set(),
              count: 0,
              onTime: 0,
              overTen: 0,
              late: 0,
              early: 0,
              deviations: [],
            };
            carriers.set(meta.carrier, totals);
          }
          if (meta.number) totals.routes.add(meta.number);
          totals.count++;
          if (status === "onTime") totals.onTime++;
          if (status === "late") totals.late++;
          if (status === "early") totals.early++;
          if (status === "late" && deviation > 10) totals.overTen++;
          totals.deviations.push(deviation);
        }

        const actual = plan + deviation;
        const previous = previousArrivals.get(stop);
        if (previous) {
          const interval = Math.abs(actual - previous.actual);
          samples++;
          if (Math.abs(interval - (plan - previous.plan)) <= intervalTolerance)
            within++;
          if (interval <= pairedGap && !hasPaired) {
            paired++;
            hasPaired = true;
          }
        }
        previousArrivals.set(stop, { plan, actual });
      },
    );
    return { ...month, rate: readCounts(summary).rate };
  });

  const allSorted = [...allDeviations].sort((a, b) => a - b);
  const lateSorted = [...lateDeviations].sort((a, b) => a - b);
  const counts = readCounts(summary);
  const entryList = Array.from(carriers.values(), carrierEntry).sort(
    (a, b) =>
      (b.lateShare ?? 0) - (a.lateShare ?? 0) ||
      b.late - a.late ||
      a.name.localeCompare(b.name, "ru"),
  );

  return {
    points,
    summary: {
      ...counts,
      average: mean(allDeviations),
      median: medianOf(allSorted),
      lateAverage: mean(lateDeviations),
      lateMedian: medianOf(lateSorted),
      early,
      earlyRate: summary.count
        ? Math.round((early / summary.count) * 1000) / 10
        : null,
      missed: summary.count ? missed : null,
      missing: hasTrips ? missing : null,
      cancelled: null,
      p90: percentile(lateSorted, 0.9),
      p95: percentile(lateSorted, 0.95),
      tails: [15, 20, 30].map((threshold) => ({
        threshold,
        rate: summary.count
          ? (lateDeviations.filter((minutes) => minutes > threshold).length /
              summary.count) *
            100
          : null,
      })),
    },
    intervals: {
      samples,
      rate: punctualityRate(within, samples),
      paired: samples ? paired : null,
    },
    ranking: { route: finish(routeGroups), stop: finish(stopGroups) },
    carriers: { entries: entryList, unassigned: unassignedRoutes.size },
    cells: { route: finish(routeCells), stop: finish(stopCells) },
    hours: finish(hours),
    defects: { bigJump: 0, stuck: 0, offRoute: 0, gpsLoss: 0 },
    planSources: ["median"],
  };
}
