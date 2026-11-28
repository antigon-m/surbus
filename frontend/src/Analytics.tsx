import {
  Activity,
  ChartNoAxesCombined,
  ChevronDown,
  CircleAlert,
  Snowflake,
  Thermometer,
} from "lucide-react";
import { useState } from "react";
import {
  intervalStats,
  intervalTolerance,
  summarize,
  tolerance,
  type Trip,
} from "./demo";

const decimal = new Intl.NumberFormat("ru-RU", { maximumFractionDigits: 1 });

export function percent(rate: number | null) {
  return rate === null ? "—" : `${decimal.format(rate)}%`;
}

interface MonthPoint {
  id: string;
  label: string;
  rate: number | null;
  temperature: number;
  condition: string;
}

export function Trend({
  points,
  monthId,
  hourlyTrips,
  hourRange,
  onMonth,
}: {
  points: MonthPoint[];
  monthId: string;
  hourlyTrips: Trip[];
  hourRange: { start: number; end: number };
  onMonth: (id: string) => void;
}) {
  const [byHour, setByHour] = useState(false);
  const [weather, setWeather] = useState(false);
  const showWeather = weather && !byHour;
  const chartPoints = byHour
    ? Array.from({ length: hourRange.end - hourRange.start }, (_, index) => {
        const hour = hourRange.start + index;
        const { rate } = summarize(
          hourlyTrips.filter((trip) => Math.floor(trip.plan / 60) === hour),
        );
        return {
          id: String(hour),
          label: `${String(hour).padStart(2, "0")}:00`,
          rate,
        };
      })
    : points;

  return (
    <section className="panel trend" aria-labelledby="trend-title">
      <div className="panel-heading">
        <div>
          <h2 id="trend-title">Динамика пунктуальности</h2>
          <p>
            {byHour
              ? "По часу планового прибытия за выбранный месяц"
              : "Доля прибытий в допуске по месяцам"}
          </p>
        </div>
        <div className="segmented" role="group" aria-label="Шаг графика">
          <button aria-pressed={!byHour} onClick={() => setByHour(false)}>
            Месяцы
          </button>
          <button aria-pressed={byHour} onClick={() => setByHour(true)}>
            Часы
          </button>
        </div>
      </div>

      <div className="chart-scroll">
        <div
          className={`chart${byHour ? " hourly" : ""}${showWeather ? " with-weather" : ""}`}
        >
          <div className="chart-axis" aria-hidden="true">
            {[100, 75, 50, 25, 0].map((value) => (
              <span key={value}>{value}%</span>
            ))}
          </div>
          <div className="chart-body">
            <div className="chart-lines" aria-hidden="true">
              <i />
              <i />
              <i />
              <i />
              <i />
            </div>
            <div className="chart-bars">
              {chartPoints.map((point) => {
                const selected = !byHour && point.id === monthId;
                const meteorology = showWeather
                  ? points.find(({ id }) => id === point.id)
                  : undefined;
                const label = `${point.label} · ${point.rate === null ? "нет данных" : percent(point.rate)}`;
                const content = (
                  <>
                    <span className="chart-bar-space">
                      {point.rate === null ? (
                        <span className="empty-bar">—</span>
                      ) : (
                        <span
                          className="chart-bar"
                          style={{ height: `${point.rate}%` }}
                        >
                          <span>{percent(point.rate)}</span>
                        </span>
                      )}
                      {meteorology && (
                        <span
                          className="weather-point"
                          style={{
                            bottom: `${(meteorology.temperature + 20) * 2}%`,
                          }}
                          title={`${meteorology.temperature} °C · ${meteorology.condition}`}
                        />
                      )}
                    </span>
                    <span className="chart-date">{point.label}</span>
                    {meteorology && (
                      <span className="weather-label">
                        {meteorology.condition !== "Без снега" && (
                          <Snowflake size={11} aria-hidden="true" />
                        )}
                        {meteorology.temperature > 0 ? "+" : ""}
                        {meteorology.temperature}°
                      </span>
                    )}
                  </>
                );
                return byHour ? (
                  <div
                    className="chart-column"
                    role="img"
                    aria-label={label}
                    title={label}
                    key={point.id}
                  >
                    {content}
                  </div>
                ) : (
                  <button
                    className="chart-column"
                    aria-label={
                      meteorology
                        ? `${label}, ${meteorology.temperature} °C, ${meteorology.condition}`
                        : label
                    }
                    aria-pressed={selected}
                    title={label}
                    onClick={() => onMonth(point.id)}
                    key={point.id}
                  >
                    {content}
                  </button>
                );
              })}
            </div>
          </div>
          {showWeather && (
            <div className="chart-axis temperature-axis" aria-hidden="true">
              {[30, 18, 5, -7, -20].map((value) => (
                <span key={value}>
                  {value > 0 ? "+" : ""}
                  {value}°
                </span>
              ))}
            </div>
          )}
        </div>
      </div>
      <div className="trend-footer">
        <span className="trend-key">
          <i /> В графике
        </span>
        {!byHour && (
          <label className="weather-toggle">
            <input
              type="checkbox"
              checked={weather}
              onChange={(event) => setWeather(event.target.checked)}
            />
            <Thermometer size={15} aria-hidden="true" /> Демо-погода
          </label>
        )}
      </div>
      {showWeather && (
        <div className="weather-events">
          {points
            .filter(({ condition }) => condition !== "Без снега")
            .map(({ id, label, condition }) => (
              <span key={id}>
                <Snowflake size={13} aria-hidden="true" /> {label} · {condition}
              </span>
            ))}
        </div>
      )}
    </section>
  );
}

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
