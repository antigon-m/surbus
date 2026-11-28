import type { Group, Trip } from "./model";

export const tolerance = 3;
export const intervalTolerance = 5;
const pairedGap = 5;

function punctualityRate(onTime: number, total: number) {
  return total ? Math.round((onTime / total) * 100) : null;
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
  const rate = punctualityRate(
    counted.filter((trip) => trip.status === "onTime").length,
    count,
  );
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

export function ratesBy(trips: Trip[], group: Group) {
  const counts = new Map<number, { total: number; onTime: number }>();
  for (const trip of trips) {
    if (trip.status === "missing") continue;
    const id = trip[group];
    const count = counts.get(id) ?? { total: 0, onTime: 0 };
    count.total++;
    if (trip.status === "onTime") count.onTime++;
    counts.set(id, count);
  }
  return new Map(
    Array.from(counts, ([id, count]) => [
      id,
      punctualityRate(count.onTime, count.total),
    ]),
  );
}
