import {
  Activity,
  BusFront,
  ChartNoAxesCombined,
  CircleAlert,
  Clock3,
  Target,
} from "lucide-react";
import { percent } from "./format";
import { tolerance } from "./metrics";
import type { AnalyticsReport } from "./report";

const decimal = new Intl.NumberFormat("ru-RU", {
  maximumFractionDigits: 1,
  minimumFractionDigits: 1,
});
const integer = new Intl.NumberFormat("ru-RU");

export function SummaryCards({
  metrics,
}: {
  metrics: AnalyticsReport["summary"];
}) {
  const cards = [
    {
      label: "В пределах графика",
      value: percent(metrics.rate),
      meta: `Допуск ±${tolerance} мин`,
      icon: Target,
      tone: "green",
    },
    {
      label: "Среднее отклонение",
      value: metrics.average === null ? "—" : decimal.format(metrics.average),
      unit: metrics.average === null ? "" : "мин",
      meta: "По всем прибытиям",
      icon: Clock3,
      tone: "orange",
    },
    {
      label: "Медиана отклонения",
      value: metrics.median === null ? "—" : decimal.format(metrics.median),
      unit: metrics.median === null ? "" : "мин",
      meta: "По всем прибытиям",
      icon: Activity,
      tone: "purple",
    },
    {
      label: "Раньше графика",
      value: metrics.early === null ? "—" : integer.format(metrics.early),
      unit: metrics.early === null ? "" : "рейсов",
      meta: `Доля ${percent(metrics.earlyRate)}`,
      icon: ChartNoAxesCombined,
      tone: "green",
    },
    {
      label: "Выпавшие рейсы",
      value: metrics.missed === null ? "—" : integer.format(metrics.missed),
      meta: "Пропущено по расписанию",
      icon: BusFront,
      tone: "red",
    },
    {
      label: "Без наблюдения GPS",
      value: metrics.missing === null ? "—" : integer.format(metrics.missing),
      meta: "Рейсы без меток на линии",
      icon: CircleAlert,
      tone: "orange",
    },
  ];

  return (
    <section className="metric-grid" aria-label="Сводные показатели">
      {cards.map(({ label, value, unit, meta, icon: Icon, tone }) => (
        <article className="panel metric" key={label}>
          <div className="metric-heading">
            <span>{label}</span>
            <span className={`metric-icon ${tone}`}>
              <Icon size={17} aria-hidden="true" />
            </span>
          </div>
          <div className="metric-value">
            {value}
            {unit && <small>{unit}</small>}
          </div>
          <p>{meta}</p>
        </article>
      ))}
    </section>
  );
}
