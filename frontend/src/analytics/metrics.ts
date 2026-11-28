import type { Trip } from "./model";

export const tolerance = 3;
export const intervalTolerance = 5;
export const pairedGap = 5;

export function punctualityRate(onTime: number, total: number) {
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

export function heatLevel(rate: number | null) {
  if (rate === null) return "missing";
  if (rate < 65) return "critical";
  if (rate < 80) return "low";
  if (rate < 90) return "mid";
  return "high";
}
