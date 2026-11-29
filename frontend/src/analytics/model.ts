export type Group = "route" | "stop";
export type Status = "onTime" | "late" | "early" | "missed" | "missing";

export const statusNames: Record<Status, string> = {
  onTime: "В графике",
  late: "Опоздание",
  early: "Раньше графика",
  missed: "Рейс выпал",
  missing: "Нет GPS",
};

export interface Trip {
  id: string;
  runId: string;
  day: number;
  route: number;
  stop: number;
  plan: number;
  deviation: number | null;
  status: Status;
}

export interface TripSelection {
  heading: string;
  date: string;
  trips: Trip[];
  load?: () => Promise<Trip[]>;
}
