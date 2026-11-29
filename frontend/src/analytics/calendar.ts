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

export interface MonthOption {
  id: string;
  label: string;
}

/** Идентификатор текущего месяца в формате `YYYY-MM`. */
export function currentMonthId(now = new Date()) {
  return `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, "0")}`;
}

/** Идентификатор сегодняшней даты в формате `YYYY-MM-DD` по времени Сургута. */
export function todayDateId(now = new Date()) {
  const parts = new Intl.DateTimeFormat("en-CA", {
    timeZone: "Asia/Yekaterinburg",
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
  }).formatToParts(now);
  const value = (type: string) =>
    parts.find((part) => part.type === type)?.value ?? "";
  return `${value("year")}-${value("month")}-${value("day")}`;
}

/** Месяц выбранной даты в формате `YYYY-MM`. */
export function monthOfDate(dateId: string) {
  return dateId.slice(0, 7);
}

/** День выбранной даты. */
export function dayOfDate(dateId: string) {
  return Number(dateId.slice(8, 10));
}

/** Подпись выбранной даты. */
export function dateIdLabel(dateId: string) {
  const [year, month, day] = dateId.split("-").map(Number);
  return new Intl.DateTimeFormat("ru-RU", {
    day: "numeric",
    month: "long",
    year: "numeric",
    timeZone: "UTC",
  }).format(new Date(Date.UTC(year, month - 1, day)));
}

/** Название месяца по идентификатору `YYYY-MM` с заглавной буквы. */
export function monthName(month: string) {
  const label = dateLabel(month, 1, { month: "long" });
  return label.charAt(0).toUpperCase() + label.slice(1);
}

/**
 * Варианты выбора периода в обычном режиме: последние месяцы, включая текущий.
 *
 * Окно совпадает с `lookback` расчёта статистики на бэкенде, поэтому в
 * списке только те месяцы, за которые сервис готов отдать отчёт.
 */
export function recentMonths(count: number, now = new Date()): MonthOption[] {
  const options: MonthOption[] = [];
  for (let offset = count - 1; offset >= 0; offset -= 1) {
    const date = new Date(now.getFullYear(), now.getMonth() - offset, 1);
    const id = `${date.getFullYear()}-${String(date.getMonth() + 1).padStart(2, "0")}`;
    options.push({ id, label: monthName(id) });
  }
  return options;
}
