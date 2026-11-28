import type { LatLngTuple } from "leaflet";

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
  carrier?: string;
  stopIds: number[] | null;
  directions: RouteDirection[];
  label?: LatLngTuple;
}

export interface RouteDirection {
  id: string;
  label: string;
  path: LatLngTuple[];
  stopIds: number[];
}

export interface MapNetwork {
  routes: MapRoute[];
  stops: MapStop[];
}

export interface RouteGeometry {
  directions: (Omit<RouteDirection, "stopIds"> & { stops: MapStop[] })[];
  carrier?: string;
}

export interface VehiclePosition {
  id: string;
  routeNumber: string;
  directionId?: string;
  position: LatLngTuple;
}
