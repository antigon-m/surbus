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
  stopIds: number[] | null;
  paths: LatLngTuple[][];
  label?: LatLngTuple;
}

export interface MapNetwork {
  routes: MapRoute[];
  stops: MapStop[];
}
