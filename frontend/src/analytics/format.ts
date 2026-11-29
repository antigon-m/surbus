const decimal = new Intl.NumberFormat("ru-RU", { maximumFractionDigits: 1 });

export function percent(rate: number | null) {
  return rate === null ? "—" : `${decimal.format(rate)}%`;
}

/** Подпись источника нормы прибытия для отчёта и диагностики. */
export function planLabel(sources: string[]) {
  const names = sources.map((source) =>
    source === "schedule"
      ? "плановое расписание"
      : source === "median"
        ? "медиана фактических интервалов"
        : source,
  );
  return names.length ? names.join(" и ") : "нет данных";
}
