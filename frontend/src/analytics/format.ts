const decimal = new Intl.NumberFormat("ru-RU", { maximumFractionDigits: 1 });

export function percent(rate: number | null) {
  return rate === null ? "—" : `${decimal.format(rate)}%`;
}
