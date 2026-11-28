import {
  Activity,
  ChartNoAxesCombined,
  ChevronDown,
  CircleAlert,
  TriangleAlert,
} from "lucide-react";
import { intervalTolerance, pairedGap, tolerance } from "./metrics";
import type { AnalyticsReport } from "./report";
import { percent } from "./format";

const decimal = new Intl.NumberFormat("ru-RU", { maximumFractionDigits: 1 });

function minutes(value: number | null) {
  return value === null ? "—" : `${value} мин`;
}

function planLabel(sources: string[]) {
  const names = sources.map((source) =>
    source === "schedule"
      ? "плановое расписание"
      : source === "median"
        ? "медиана фактических интервалов"
        : source,
  );
  return names.length ? names.join(" и ") : "нет данных";
}

export function Diagnostics({
  metrics,
  intervals,
  defects,
  planSources,
}: {
  metrics: AnalyticsReport["summary"];
  intervals: AnalyticsReport["intervals"];
  defects: AnalyticsReport["defects"];
  planSources: string[];
}) {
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
              Индекс равен доле прибытий в допуске ±{tolerance} мин за вычетом
              половины доли опозданий более чем на 10 мин. Среднее и медиана
              считаются по всем прибытиям, включая ранние.
            </p>
            <p>
              Норма прибытия берётся из расписания, если оно импортировано.
              Иначе используется медиана фактических интервалов — она же
              остаётся метрикой регулярности. Выпавшие рейсы — плановые рейсы
              без прибытия; без GPS — рейсы, когда на линии не было меток;
              отменённые — пропуски при работающем маршруте.
            </p>
            <p>
              Регулярность измеряется по последовательным фактическим прибытиям
              одного маршрута на одной остановке в пределах дня. Допуск к
              плановому интервалу составляет ±{intervalTolerance} мин. При
              интервале до {pairedGap} мин включительно второй рейс считается
              сдвоенным.
            </p>
            <p>
              P90 и P95 считаются среди опоздавших прибытий. Дефекты данных —
              резкие скачки координат, «залипание» приёмника, точки вне линии и
              потери GPS — исключаются из расчёта и учтены отдельно.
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
              <dt>Без GPS</dt>
              <dd>{metrics.missing ?? "—"}</dd>
            </div>
            <div>
              <dt>Отменённые</dt>
              <dd>{metrics.cancelled ?? "—"}</dd>
            </div>
            <div>
              <dt>Сдвоенные</dt>
              <dd>{intervals.paired ?? "—"}</dd>
            </div>
          </dl>
        </article>
        <article className="panel diagnostic-card">
          <h3>
            <TriangleAlert size={19} aria-hidden="true" /> Дефекты данных
          </h3>
          <dl>
            <div>
              <dt>Скачки координат</dt>
              <dd>{defects.bigJump}</dd>
            </div>
            <div>
              <dt>Залипания приёмника</dt>
              <dd>{defects.stuck}</dd>
            </div>
            <div>
              <dt>Точки вне линии</dt>
              <dd>{defects.offRoute}</dd>
            </div>
            <div>
              <dt>Потери GPS</dt>
              <dd>{defects.gpsLoss}</dd>
            </div>
          </dl>
          <p className="plan-source">Норма: {planLabel(planSources)}</p>
        </article>
      </div>
    </section>
  );
}
