import type { LatLngTuple } from "leaflet";
import { routeGeometry, stopLocations } from "./cityNetwork";
import { routes, stops } from "./demo";

export interface MapStop {
  id: number;
  name: string;
  position: LatLngTuple;
  direction?: string | null;
  label?: string;
}

export interface MapRoute {
  id: number;
  number: string;
  name: string;
  color: string;
  stopIds: number[] | null;
  paths: LatLngTuple[][];
  label?: LatLngTuple;
}

export interface MapNetwork {
  routes: MapRoute[];
  stops: MapStop[];
}

export const demoNetwork: MapNetwork = {
  stops: stops.map((stop) => ({ ...stop, position: stopLocations[stop.id] })),
  routes: routes.map(({ id, name, stops: stopIds }) => ({
    id,
    name,
    stopIds,
    number: String(id),
    color: routeGeometry[id].color,
    paths: [routeGeometry[id].path],
    label: routeGeometry[id].label,
  })),
};
