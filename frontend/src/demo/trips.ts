import { monthDays } from "../analytics/calendar";
import { tolerance } from "../analytics/metrics";
import type { Status, Trip } from "../analytics/model";
import type { DemoMonth } from "./months";

export interface TripRoute {
  id: number;
  stopIds: number[] | null;
}

export interface TripFilter {
  days?: ReadonlySet<number>;
  hours?: { start: number; end: number };
  route?: number;
  stop?: number;
}

type VisitTrip = (
  day: number,
  route: number,
  stop: number,
  plan: number,
  status: Status,
  deviation: number | null,
  run: number,
) => void;

const weekdayAdjustments = [6, -6, 2, -15, -4, 6, 3];

export function visitNetworkTrips(
  month: DemoMonth,
  monthIndex: number,
  routes: TripRoute[],
  filter: TripFilter,
  visit: VisitTrip,
) {
  const days = monthDays(month.id);
  const firstMinute = filter.hours ? filter.hours.start * 60 : 0;
  const lastMinute = filter.hours ? filter.hours.end * 60 : Infinity;

  for (const { id, stopIds: stops } of routes) {
    if (!stops?.length || (filter.route !== undefined && filter.route !== id))
      continue;
    const stopIndex =
      filter.stop === undefined ? -1 : stops.indexOf(filter.stop);
    if (filter.stop !== undefined && stopIndex === -1) continue;
    const firstStop = stopIndex === -1 ? 0 : stopIndex;
    const lastStop = stopIndex === -1 ? stops.length : stopIndex + 1;
    const rate = 67 + (Math.abs(id * 31) % 30);

    for (const day of days) {
      if (filter.days && !filter.days.has(day)) continue;
      const threshold =
        rate + weekdayAdjustments[(day - 1) % 7] + month.variation;
      for (let run = 0; run < 6; run++) {
        const seed = (run * 37 + id * 17 + day * 13 + monthIndex * 19) % 100;
        const missing = seed === 3;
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
        const basePlan = 390 + run * 165 + (id % 30);
        for (let index = firstStop; index < lastStop; index++) {
          const plan = basePlan + (index % 36) * 2;
          if (plan >= firstMinute && plan < lastMinute)
            visit(day, id, stops[index], plan, status, deviation, run);
        }
      }
    }
  }
}

export function makeNetworkTrips(
  month: DemoMonth,
  monthIndex: number,
  routes: TripRoute[],
  filter: TripFilter = {},
) {
  const trips: Trip[] = [];
  visitNetworkTrips(
    month,
    monthIndex,
    routes,
    filter,
    (day, route, stop, plan, status, deviation, run) => {
      const runId = `${month.id}-${day}-${route}-${run}`;
      trips.push({
        id: `${runId}-${stop}`,
        runId,
        day,
        route,
        stop,
        plan,
        deviation,
        status,
      });
    },
  );
  return trips;
}
