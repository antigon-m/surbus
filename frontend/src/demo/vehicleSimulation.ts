import L, { type LatLngTuple } from "leaflet";
import type { MapRoute, VehiclePosition } from "../transport/model";

const metersPerSecond = 24;

export function createDemoFleet(routes: MapRoute[]) {
  const services = routes.flatMap((route) =>
    route.directions.flatMap(({ path, id: directionId }) => {
      let distance = 0;
      const segments = path.slice(1).flatMap((to, index) => {
        const from = path[index];
        const length = L.latLng(from).distanceTo(to);
        if (!length) return [];
        const start = distance;
        distance += length;
        return [{ from, to, start, end: distance }];
      });
      return distance
        ? [
            {
              id: `demo-${route.id}-${directionId}`,
              routeNumber: route.number,
              directionId,
              segments,
              distance,
            },
          ]
        : [];
    }),
  );
  return services.map((service, index) => ({
    ...service,
    offset: service.distance * ((index + 1) / (services.length + 1)),
  }));
}

export type DemoFleet = ReturnType<typeof createDemoFleet>;

export function demoPositions(
  fleet: DemoFleet,
  elapsed: number,
): VehiclePosition[] {
  return fleet.map(
    ({ id, routeNumber, directionId, segments, distance, offset }) => {
      const progress = (offset + elapsed * metersPerSecond) % (distance * 2);
      // Reverse along the same route at the terminus.
      const cursor = Math.min(progress, distance * 2 - progress);
      const { from, to, start, end } =
        segments.find((segment) => cursor <= segment.end) ??
        segments[segments.length - 1];
      const fraction = (cursor - start) / (end - start);
      const position: LatLngTuple = [
        from[0] + (to[0] - from[0]) * fraction,
        from[1] + (to[1] - from[1]) * fraction,
      ];
      return { id, routeNumber, directionId, position };
    },
  );
}
