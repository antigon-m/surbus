import { monthDays } from "../analytics/calendar";
import { tolerance } from "../analytics/metrics";
import type { Trip } from "../analytics/model";
import { months, type DemoMonth } from "./months";
import { demoRoutes } from "./network";

const gap = 43;

export const demoTrips = new Map(
  months.map((month, index) => [month.id, makeTrips(month, index, demoRoutes)]),
);

export function makeNetworkTrips(
  month: DemoMonth,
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
  month: DemoMonth,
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
