import type { TripFilter, TripRoute } from "../demo/trips";
import { visitNetworkTrips } from "../demo/trips";
import type { DemoMonth } from "../demo/months";
import { punctualityRate } from "./metrics";

const emptyRates = new Map<number, number | null>();
export const noMapRates = { routeRates: emptyRates, stopRates: emptyRates };

export function mapRates(
  month: DemoMonth,
  index: number,
  routes: TripRoute[],
  filter: TripFilter,
) {
  const routeCounts = new Map<number, [number, number]>();
  const stopCounts = new Map<number, [number, number]>();
  function record(
    counts: Map<number, [number, number]>,
    id: number,
    onTime: boolean,
  ) {
    let row = counts.get(id);
    if (!row) {
      row = [0, 0];
      counts.set(id, row);
    }
    row[0]++;
    if (onTime) row[1]++;
  }

  visitNetworkTrips(
    month,
    index,
    routes,
    { days: filter.days, hours: filter.hours },
    (_, route, stop, _plan, status) => {
      if (status === "missing") return;
      if (filter.stop === undefined || stop === filter.stop)
        record(routeCounts, route, status === "onTime");
      if (filter.route === undefined || route === filter.route)
        record(stopCounts, stop, status === "onTime");
    },
  );

  return {
    routeRates: new Map(
      Array.from(routeCounts, ([id, [count, onTime]]) => [
        id,
        punctualityRate(onTime, count),
      ]),
    ),
    stopRates: new Map(
      Array.from(stopCounts, ([id, [count, onTime]]) => [
        id,
        punctualityRate(onTime, count),
      ]),
    ),
  };
}
