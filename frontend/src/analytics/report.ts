import { months } from "../demo/months";
import { visitNetworkTrips, type TripRoute } from "../demo/trips";
import { intervalTolerance, pairedGap, punctualityRate } from "./metrics";
import type { Status } from "./model";
import { cellKey, tripFilter, type Period } from "./period";

export interface ReportInput extends Period {
  routes: (TripRoute & { carrier?: string })[];
  monthId: string;
  routeId: string;
  stopId: string;
}

type Counts = { count: number; onTime: number; overTen: number };

function increment(counts: Counts, status: Status, deviation: number | null) {
  if (status === "missing") return;
  counts.count++;
  if (status === "onTime") counts.onTime++;
  if (status === "late" && deviation !== null && deviation > 10)
    counts.overTen++;
}

function record(
  groups: Map<number, Counts>,
  key: number,
  status: Status,
  deviation: number | null,
) {
  let counts = groups.get(key);
  if (!counts) {
    counts = { count: 0, onTime: 0, overTen: 0 };
    groups.set(key, counts);
  }
  increment(counts, status, deviation);
}

function readCounts({ count, onTime, overTen }: Counts) {
  const rate = punctualityRate(onTime, count);
  return {
    count,
    rate,
    score:
      rate === null
        ? null
        : Math.max(0, Math.round(rate - (overTen / count) * 50)),
  };
}

function finish(groups: Map<number, Counts>) {
  return new Map(
    Array.from(groups, ([key, counts]) => [key, readCounts(counts)]),
  );
}

function rankCarriers(
  routes: ReportInput["routes"],
  routeGroups: Map<number, Counts>,
) {
  const carriers = new Map<string, Counts & { name: string; routes: number }>();
  let unassigned = 0;
  for (const { id, carrier } of routes) {
    const route = routeGroups.get(id);
    if (!route?.count) continue;
    if (!carrier) {
      unassigned++;
      continue;
    }
    const key = carrier
      .normalize("NFKC")
      .replace(/\s+/g, " ")
      .toLocaleLowerCase("ru");
    const totals = carriers.get(key) ?? {
      name: carrier,
      routes: 0,
      count: 0,
      onTime: 0,
      overTen: 0,
    };
    totals.routes++;
    totals.count += route.count;
    totals.onTime += route.onTime;
    totals.overTen += route.overTen;
    carriers.set(key, totals);
  }
  return {
    entries: Array.from(carriers.values(), (totals) => ({
      name: totals.name,
      routes: totals.routes,
      ...readCounts(totals),
    })).sort(
      (a, b) =>
        (a.score ?? Infinity) - (b.score ?? Infinity) ||
        a.name.localeCompare(b.name, "ru"),
    ),
    unassigned,
  };
}

export function calculateReport(input: ReportInput) {
  const summary = { count: 0, onTime: 0, overTen: 0 };
  const routeGroups = new Map<number, Counts>();
  const stopGroups = new Map<number, Counts>();
  const routeCells = new Map<number, Counts>();
  const stopCells = new Map<number, Counts>();
  const hours = new Map<number, Counts>();
  const delays = new Map<number, number>();
  let lateCount = 0,
    lateSum = 0,
    missed = 0,
    missing = 0,
    paired = 0;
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

  const points = months.map((month, index) => {
    const filter = tripFilter(month.id, input, input.routeId, input.stopId);
    if (month.id !== input.monthId) {
      const totals = { count: 0, onTime: 0, overTen: 0 };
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
        if (status === "late") {
          delays.set(deviation, (delays.get(deviation) ?? 0) + 1);
          lateSum += deviation;
          lateCount++;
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

  const histogram = [...delays].sort(([a], [b]) => a - b);
  function delayAt(index: number) {
    let count = 0;
    for (const [delay, frequency] of histogram) {
      count += frequency;
      if (index < count) return delay;
    }
    return 0;
  }

  return {
    points,
    summary: {
      ...readCounts(summary),
      average: lateCount ? lateSum / lateCount : null,
      median: lateCount
        ? (delayAt(Math.floor((lateCount - 1) / 2)) +
            delayAt(Math.floor(lateCount / 2))) /
          2
        : null,
      missed: summary.count ? missed : null,
      p90: lateCount ? delayAt(Math.ceil(lateCount * 0.9) - 1) : null,
      p95: lateCount ? delayAt(Math.ceil(lateCount * 0.95) - 1) : null,
      tails: [15, 20, 30].map((threshold) => ({
        threshold,
        rate: summary.count
          ? (histogram.reduce(
              (count, [delay, frequency]) =>
                delay > threshold ? count + frequency : count,
              0,
            ) /
              summary.count) *
            100
          : null,
      })),
    },
    intervals: {
      samples,
      rate: punctualityRate(within, samples),
      paired: samples ? paired : null,
      missing: hasTrips ? missing : null,
    },
    ranking: { route: finish(routeGroups), stop: finish(stopGroups) },
    carriers: rankCarriers(input.routes, routeGroups),
    cells: { route: finish(routeCells), stop: finish(stopCells) },
    hours: finish(hours),
  };
}

export type AnalyticsReport = ReturnType<typeof calculateReport>;
