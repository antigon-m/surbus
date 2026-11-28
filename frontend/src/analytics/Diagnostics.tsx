import {
  Activity,
  ChartNoAxesCombined,
  ChevronDown,
  CircleAlert,
} from "lucide-react";
import {
  intervalStats,
  intervalTolerance,
  summarize,
  tolerance,
} from "./metrics";
import type { Trip } from "./model";
import { percent } from "./format";

const decimal = new Intl.NumberFormat("ru-RU", { maximumFractionDigits: 1 });

function minutes(value: number | null) {
  return value === null ? "—" : `${value} мин`;
}

export function Diagnostics({ trips }: { trips: Trip[] }) {
  const metrics = summarize(trips);
  const intervals = intervalStats(trips);

  return (
    <section
      className="diagnostics"
      id="diagnostics"
      aria-labelledby="diagnostic-title"
    >
      <div className="diagnostic-heading">
        <h2 id="diagnostic-title">Диагностика рейсов</h2>
        <details className="metric-method">
          <summary>
            Как считаются метрики <ChevronDown size={15} aria-hidden="true" />
          </summary>
          <div>
            <p>
              Индекс демо равен доле прибытий в допуске ±{tolerance} мин за
              вычетом половины доли опозданий более чем на 10 мин.
              Подтверждённые выпавшие рейсы входят в расчёт пунктуальности,
              пропуски GPS исключаются.
            </p>
            <p>
              Регулярность измеряется по последовательным фактическим прибытиям
              одного маршрута на одной остановке в пределах дня. Допуск к
              плановому интервалу составляет ±{intervalTolerance} мин. При
              интервале до {intervalTolerance} мин включительно второй рейс
              считается сдвоенным.
            </p>
            <p>
              P90 и P95 считаются среди опоздавших прибытий. Доли превышений
              считаются от всех событий, учтённых в пунктуальности.
            </p>
          </div>
        </details>
      </div>
      <div className="diagnostic-grid">
        <article className="panel diagnostic-card">
          <h3>
            <Activity size={19} aria-hidden="true" /> Интервалы движения
          </h3>
          <dl>
            <div>
              <dt>Пунктуальность</dt>
              <dd>{percent(metrics.rate)}</dd>
            </div>
            <div>
              <dt>Регулярность интервалов</dt>
              <dd>{percent(intervals.rate)}</dd>
            </div>
          </dl>
          <p>
            {decimal.format(intervals.samples)} интервалов между наблюдаемыми
            рейсами
          </p>
        </article>
        <article className="panel diagnostic-card">
          <h3>
            <ChartNoAxesCombined size={19} aria-hidden="true" /> Длинные
            задержки
          </h3>
          <dl>
            <div>
              <dt>90-й перцентиль</dt>
              <dd>{minutes(metrics.p90)}</dd>
            </div>
            <div>
              <dt>95-й перцентиль</dt>
              <dd>{minutes(metrics.p95)}</dd>
            </div>
          </dl>
          <ul className="tail-list" aria-label="Доля задержек сверх порога">
            {metrics.tails.map(({ threshold, rate }) => (
              <li key={threshold}>
                <span>&gt;{threshold} мин</span>{" "}
                <strong>{percent(rate)}</strong>
              </li>
            ))}
          </ul>
        </article>
        <article className="panel diagnostic-card">
          <h3>
            <CircleAlert size={19} aria-hidden="true" /> Сбои рейсов
          </h3>
          <dl>
            <div>
              <dt>Выпавшие</dt>
              <dd>{metrics.missed ?? "—"}</dd>
            </div>
            <div>
              <dt>Сдвоенные</dt>
              <dd>{intervals.paired ?? "—"}</dd>
            </div>
            <div>
              <dt>Без наблюдения GPS</dt>
              <dd>{intervals.missing ?? "—"}</dd>
            </div>
          </dl>
        </article>
      </div>
    </section>
  );
}
