import { Activity, BusFront, Clock3, Target } from "lucide-react";
import { percent } from "./format";
import { summarize, tolerance } from "./metrics";
import type { Trip } from "./model";

const decimal = new Intl.NumberFormat("ru-RU", {
  maximumFractionDigits: 1,
  minimumFractionDigits: 1,
});
const integer = new Intl.NumberFormat("ru-RU");

export function SummaryCards({ trips }: { trips: Trip[] }) {
  const metrics = summarize(trips);
  const cards = [
    {
      label: "В пределах графика",
      value: percent(metrics.rate),
      meta: `Допуск ±${tolerance} мин`,
      icon: Target,
      tone: "green",
    },
    {
      label: "Среднее опоздание",
      value: metrics.average === null ? "—" : decimal.format(metrics.average),
      unit: metrics.average === null ? "" : "мин",
      meta: "Среди опоздавших прибытий",
      icon: Clock3,
      tone: "orange",
    },
    {
      label: "Медиана опозданий",
      value: metrics.median === null ? "—" : decimal.format(metrics.median),
      unit: metrics.median === null ? "" : "мин",
      meta: "Среди опоздавших прибытий",
      icon: Activity,
      tone: "purple",
    },
    {
      label: "Выпавшие рейсы",
      value: metrics.missed === null ? "—" : integer.format(metrics.missed),
      meta: "Уникальные рейсы без прибытия",
      icon: BusFront,
      tone: "red",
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
