export const stops = [
  "ЖК Новин",
  "Музейный центр",
  "Дом Советов",
  "Улица Геологическая",
  "ТРЦ Аура",
  "Набережный проспект",
].map((name, id) => ({ id, name }));

export const routes = [
  { id: 5, name: "Новин — Набережный проспект", stops: [0, 2, 5], rate: 88 },
  { id: 8, name: "Аура — Дом Советов", stops: [4, 3, 2], rate: 79 },
  { id: 12, name: "Новин — Музейный центр", stops: [0, 2, 1], rate: 71 },
  {
    id: 24,
    name: "Геологическая — Набережный проспект",
    stops: [3, 1, 5],
    rate: 94,
  },
  {
    id: 28,
    name: "Аура — Музейный центр",
    stops: [4, 2, 1],
    rate: 89,
  },
  { id: 45, name: "Новин — Геологическая", stops: [0, 5, 3], rate: 92 },
];

export const months = [
  {
    id: "2026-06",
    label: "Июнь",
    temperature: 17,
    condition: "Без снега",
    variation: 5,
  },
  {
    id: "2026-07",
    label: "Июль",
    temperature: 21,
    condition: "Без снега",
    variation: 7,
  },
  {
    id: "2026-08",
    label: "Август",
    temperature: 16,
    condition: "Без снега",
    variation: 4,
  },
  {
    id: "2026-09",
    label: "Сентябрь",
    temperature: 9,
    condition: "Без снега",
    variation: 1,
  },
  {
    id: "2026-10",
    label: "Октябрь",
    temperature: 1,
    condition: "Гололёд",
    variation: -4,
  },
  {
    id: "2026-11",
    label: "Ноябрь",
    temperature: -11,
    condition: "Снегопад",
    variation: -1,
  },
];

export const dayParts = [
  { id: "morning", label: "Утро · 06:00–11:59", start: 6, end: 12 },
  { id: "afternoon", label: "День · 12:00–16:59", start: 12, end: 17 },
  { id: "evening", label: "Вечер · 17:00–23:59", start: 17, end: 24 },
];

export const tolerance = 3;
export const intervalTolerance = 5;
const gap = 43;
const pairedGap = 5;

export type Group = "route" | "stop";
export type Status = "onTime" | "late" | "early" | "missed" | "missing";

export const statusNames: Record<Status, string> = {
  onTime: "В графике",
  late: "Опоздание",
  early: "Раньше графика",
  missed: "Рейс выпал",
  missing: "Нет GPS",
};

export interface Trip {
  id: string;
  runId: string;
  day: number;
  route: number;
  stop: number;
  plan: number;
  deviation: number | null;
  status: Status;
}

type Month = (typeof months)[number];

export function dayDate(month: string, day: number) {
  return new Date(
    Date.UTC(Number(month.slice(0, 4)), Number(month.slice(5)) - 1, day),
  );
}

export function monthDays(month: string) {
  const end = new Date(
    Date.UTC(Number(month.slice(0, 4)), Number(month.slice(5)), 0),
  );
  return Array.from({ length: end.getUTCDate() }, (_, index) => index + 1);
}

export const demoTrips = new Map(
  months.map((month, index) => [month.id, makeTrips(month, index, routes)]),
);

export function makeNetworkTrips(
  month: Month,
  monthIndex: number,
  networkRoutes: { id: number; stopIds: number[] | null }[],
) {
  return makeTrips(
    month,
    monthIndex,
    networkRoutes.map(({ id, stopIds }) => ({
      id,
      stops: stopIds ?? [],
      rate: 67 + (Math.abs(id * 31) % 30),
    })),
    true,
  );
}

function makeTrips(
  month: Month,
  monthIndex: number,
  service: { id: number; stops: number[]; rate: number }[],
  apiNetwork = false,
): Trip[] {
  const trips: Trip[] = [];
  const days = monthDays(month.id);
  service.forEach((route, routeIndex) => {
    if (!route.stops.length) return;
    for (const day of days) {
      const threshold =
        route.rate + [6, -6, 2, -15, -4, 6, 3][(day - 1) % 7] + month.variation;
      for (let run = 0; run < (apiNetwork ? 6 : 22); run++) {
        const seed =
          (run * 37 +
            (apiNetwork ? route.id : routeIndex) * 17 +
            day * 13 +
            monthIndex * 19) %
          100;
        const missing =
          (!apiNetwork && route.id === 45 && day === 3) || seed === 3;
        const missed = seed >= 98;
        let deviation: number | null = null;
        if (!missing && !missed) {
          if (seed < threshold) deviation = (seed % 7) - tolerance;
          else if (seed % 13 === 0) deviation = 40 + (seed % 4);
          else if (seed % 6 === 0) deviation = -5;
          else deviation = 4 + (seed % 23);
        }

        const status =
          deviation === null
            ? missing
              ? "missing"
              : "missed"
            : deviation > tolerance
              ? "late"
              : deviation < -tolerance
                ? "early"
                : "onTime";
        const runId = `${month.id}-${day}-${route.id}-${run}`;

        route.stops.forEach((stop, stopIndex) => {
          trips.push({
            id: `${runId}-${stop}`,
            runId,
            day,
            route: route.id,
            stop,
            plan: apiNetwork
              ? 390 + run * 165 + (route.id % 30) + (stopIndex % 36) * 2
              : 360 + run * gap + routeIndex * 5 + stopIndex * 6,
            deviation,
            status,
          });
        });
      }
    }
  });
  return trips;
}

export function summarize(trips: Trip[]) {
  const counted = trips.filter((trip) => trip.status !== "missing");
  const late = trips
    .flatMap((trip) =>
      trip.status === "late" && trip.deviation !== null ? [trip.deviation] : [],
    )
    .sort((a, b) => a - b);
  const middle = Math.floor(late.length / 2);
  const count = counted.length;
  const rate = count
    ? Math.round(
        (counted.filter((trip) => trip.status === "onTime").length / count) *
          100,
      )
    : null;
  const overTen = count
    ? (late.filter((minutes) => minutes > 10).length / count) * 100
    : null;

  return {
    count,
    rate,
    score:
      rate === null || overTen === null
        ? null
        : Math.max(0, Math.round(rate - overTen / 2)),
    average: late.length
      ? late.reduce((sum, minutes) => sum + minutes, 0) / late.length
      : null,
    median: late.length
      ? (late[Math.floor((late.length - 1) / 2)] + late[middle]) / 2
      : null,
    missed: count
      ? new Set(
          counted
            .filter((trip) => trip.status === "missed")
            .map((trip) => trip.runId),
        ).size
      : null,
    p90: late.length ? late[Math.ceil(late.length * 0.9) - 1] : null,
    p95: late.length ? late[Math.ceil(late.length * 0.95) - 1] : null,
    tails: [15, 20, 30].map((threshold) => ({
      threshold,
      rate: count
        ? (late.filter((minutes) => minutes > threshold).length / count) * 100
        : null,
    })),
  };
}

export function intervalStats(trips: Trip[]) {
  const groups = new Map<
    string,
    { plan: number; actual: number; id: string }[]
  >();
  const missing = new Set<string>();

  for (const trip of trips) {
    if (trip.status === "missing") missing.add(trip.runId);
    if (trip.deviation === null) continue;
    const key = `${trip.day}-${trip.route}-${trip.stop}`;
    const arrivals = groups.get(key) ?? [];
    arrivals.push({
      plan: trip.plan,
      actual: trip.plan + trip.deviation,
      id: trip.runId,
    });
    groups.set(key, arrivals);
  }

  let samples = 0;
  let within = 0;
  const paired = new Set<string>();
  for (const arrivals of groups.values()) {
    arrivals.sort((a, b) => a.plan - b.plan);
    for (let i = 1; i < arrivals.length; i++) {
      const interval = Math.abs(arrivals[i].actual - arrivals[i - 1].actual);
      const plannedInterval = arrivals[i].plan - arrivals[i - 1].plan;
      samples++;
      if (Math.abs(interval - plannedInterval) <= intervalTolerance) within++;
      if (interval <= pairedGap) paired.add(arrivals[i].id);
    }
  }

  return {
    samples,
    rate: samples ? Math.round((within / samples) * 100) : null,
    paired: samples ? paired.size : null,
    missing: trips.length ? missing.size : null,
  };
}

export function heatLevel(rate: number | null) {
  if (rate === null) return "missing";
  if (rate < 65) return "critical";
  if (rate < 80) return "low";
  if (rate < 90) return "mid";
  return "high";
}

export function dateLabel(
  month: string,
  day: number,
  options: Intl.DateTimeFormatOptions,
) {
  return new Intl.DateTimeFormat("ru-RU", {
    ...options,
    timeZone: "UTC",
  }).format(dayDate(month, day));
}

export function clock(minutes: number) {
  const hours = String(Math.floor(minutes / 60)).padStart(2, "0");
  return `${hours}:${String(minutes % 60).padStart(2, "0")}`;
}
