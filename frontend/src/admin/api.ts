import { request } from "../transport/http";
import type {
  DayFilter,
  ImportReport,
  RouteGeometry,
  ScheduleVariant,
  ScheduleVariantDetail,
  Season,
  SeasonInput,
  Station,
  StopInput,
  VariantInput,
} from "./types";

function query(
  values: Record<string, string | number | boolean | undefined>,
): string {
  const params = new URLSearchParams();
  for (const [key, value] of Object.entries(values)) {
    if (value === undefined || value === "") continue;
    params.set(key, String(value));
  }
  const result = params.toString();
  return result ? `?${result}` : "";
}

export function getSeasons(signal?: AbortSignal): Promise<Season[]> {
  return request<Season[]>("/reference-schedules/seasons", { signal });
}

export function createSeason(data: SeasonInput): Promise<Season> {
  return request<Season>("/reference-schedules/seasons", {
    method: "POST",
    body: data,
  });
}

export function updateSeason(
  seasonId: number,
  data: Partial<SeasonInput>,
): Promise<Season> {
  return request<Season>(`/reference-schedules/seasons/${seasonId}`, {
    method: "PATCH",
    body: data,
  });
}

export function deleteSeason(seasonId: number): Promise<void> {
  return request<void>(`/reference-schedules/seasons/${seasonId}`, {
    method: "DELETE",
  });
}

export function getRouteGeometry(
  signal?: AbortSignal,
): Promise<RouteGeometry[]> {
  return request<RouteGeometry[]>("/routes/geometry", { signal });
}

export function getStations(signal?: AbortSignal): Promise<Station[]> {
  return request<Station[]>("/stations", { signal });
}

export function getVariants(
  routeId: number,
  seasonId: number | null,
  day: DayFilter,
  signal?: AbortSignal,
): Promise<ScheduleVariant[]> {
  return request<ScheduleVariant[]>(
    `/reference-schedules/variants${query({
      routeId,
      seasonId: seasonId ?? undefined,
      labor: day === "labor" ? true : undefined,
      saturday: day === "saturday" ? true : undefined,
      sundayHoliday: day === "sunday" ? true : undefined,
    })}`,
    { signal },
  );
}

export function getVariant(
  variantId: number,
  signal?: AbortSignal,
): Promise<ScheduleVariantDetail> {
  return request<ScheduleVariantDetail>(
    `/reference-schedules/variants/${variantId}`,
    { signal },
  );
}

export function createVariant(data: VariantInput): Promise<ScheduleVariant> {
  return request<ScheduleVariant>("/reference-schedules/variants", {
    method: "POST",
    body: data,
  });
}

export function updateVariant(
  variantId: number,
  data: Partial<VariantInput>,
): Promise<ScheduleVariant> {
  return request<ScheduleVariant>(
    `/reference-schedules/variants/${variantId}`,
    { method: "PATCH", body: data },
  );
}

export function deleteVariant(variantId: number): Promise<void> {
  return request<void>(`/reference-schedules/variants/${variantId}`, {
    method: "DELETE",
  });
}

export function replaceStops(
  variantId: number,
  entries: StopInput[],
): Promise<ScheduleVariantDetail["stops"]> {
  return request<ScheduleVariantDetail["stops"]>(
    `/reference-schedules/variants/${variantId}/stops`,
    { method: "PUT", body: { entries } },
  );
}

export function importSchedules(form: FormData): Promise<ImportReport[]> {
  return request<ImportReport[]>("/reference-schedules/import", {
    method: "POST",
    body: form,
  });
}
