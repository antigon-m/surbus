export interface Season {
  id: number;
  name: string;
  startDate: string;
  endDate: string;
}

export interface SeasonInput {
  name: string;
  startDate: string;
  endDate: string;
}

export interface RouteStation {
  id: number;
  name: string;
  description: string;
  lat: number;
  lng: number;
  direction: number;
}

export interface RouteSubroute {
  id: number;
  name: string;
  points: { lat: number; lng: number }[];
  stations: RouteStation[];
}

export interface RouteGeometry {
  id: number;
  name: string;
  shortName: string;
  number: string;
  fromStation: string;
  toStation: string;
  type: string;
  subroutes: RouteSubroute[];
  companyName?: string;
  price?: number;
}

export interface Station {
  id: number;
  name: string;
  description?: string | null;
  address?: string | null;
  direction?: number | null;
  lat: number;
  lng: number;
  shortName?: string | null;
}

export interface ScheduleVariant {
  id: number;
  routeId: number;
  startTime: string;
  seasonId: number;
  isForLaborDays: boolean;
  isForSaturdays: boolean;
  isForSundaysHolydays: boolean;
}

export interface ScheduleStop {
  variantId: number;
  stationId: number;
  time: string;
  stationName?: string | null;
}

export interface ScheduleVariantDetail extends ScheduleVariant {
  stops: ScheduleStop[];
}

export interface VariantInput {
  routeId: number;
  seasonId: number;
  startTime: string;
  isForLaborDays: boolean;
  isForSaturdays: boolean;
  isForSundaysHolydays: boolean;
}

export interface StopInput {
  stationId: number;
  time: string;
}

export type DayFilter = "" | "labor" | "saturday" | "sunday";

export interface ImportReport {
  path: string;
  routeNumber?: string | null;
  plate?: string | null;
  seasonName?: string | null;
  trips: number;
  variantsCreated: number;
  variantsReused: number;
  referenceInserted: number;
  referenceSkipped: number;
  errors: string[];
  warnings: string[];
}
