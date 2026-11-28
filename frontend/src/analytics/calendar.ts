export const dayParts = [
  { id: "morning", label: "Утро · 06:00–11:59", start: 6, end: 12 },
  { id: "afternoon", label: "День · 12:00–16:59", start: 12, end: 17 },
  { id: "evening", label: "Вечер · 17:00–23:59", start: 17, end: 24 },
];

export function dayDate(month: string, day: number) {
  return new Date(
    Date.UTC(Number(month.slice(0, 4)), Number(month.slice(5)) - 1, day),
  );
}

export function monthDays(month: string) {
  const end = new Date(
    Date.UTC(Number(month.slice(0, 4)), Number(month.slice(5)), 0),
  );
  return Array.from({ length: end.getUTCDate() }, (_, index) => index + 1);
}

export function dateLabel(
  month: string,
  day: number,
  options: Intl.DateTimeFormatOptions,
) {
  return new Intl.DateTimeFormat("ru-RU", {
    ...options,
    timeZone: "UTC",
  }).format(dayDate(month, day));
}

export function clock(minutes: number) {
  const hours = String(Math.floor(minutes / 60)).padStart(2, "0");
  return `${hours}:${String(minutes % 60).padStart(2, "0")}`;
}
