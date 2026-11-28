import { ChevronLeft, ChevronRight } from "lucide-react";
import { useState, type Ref } from "react";
import type { MapNetwork } from "../transport/model";
import { GroupChooser } from "./GroupChooser";
import { dateLabel, monthDays } from "./calendar";
import { heatLevel, summarize, tolerance } from "./metrics";
import { percent } from "./format";
import type { Group, Trip, TripSelection } from "./model";

const legend = [
  ["critical", "<65%"],
  ["low", "65–79%"],
  ["mid", "80–89%"],
  ["high", "90–100%"],
  ["missing", "Нет данных"],
];
export function Matrix({
  containerRef,
  trips,
  network,
  month,
  days,
  mode,
  onModeChange,
  routeId,
  stopId,
  onSelect,
}: {
  containerRef: Ref<HTMLElement>;
  trips: Trip[];
  network: MapNetwork;
  month: string;
  days: number[];
  mode: Group;
  onModeChange: (group: Group) => void;
  routeId: string;
  stopId: string;
  onSelect: (selection: TripSelection) => void;
}) {
  const [week, setWeek] = useState(0);
  const weeks = Math.ceil(monthDays(month).length / 7);
  const visibleDays = days.filter(
    (day) => day > week * 7 && day <= (week + 1) * 7,
  );
  const cells = new Map<string, Trip[]>();
  const included = new Set<number>();
  for (const trip of trips) {
    included.add(trip[mode]);
    const key = `${trip.day}:${trip[mode]}`;
    const bucket = cells.get(key) ?? [];
    bucket.push(trip);
    cells.set(key, bucket);
  }
  const rows = (
    mode === "route"
      ? network.routes
          .filter((route) => !routeId || route.id === Number(routeId))
          .map(({ id, name, number }) => ({ id, name, number }))
      : network.stops
          .filter((stop) => !stopId || stop.id === Number(stopId))
          .map(({ id, name, label }) => ({
            id,
            name: label ?? name,
            number: "",
          }))
  ).filter(({ id }) => included.has(id));

  return (
    <section className="panel matrix" id="matrix" ref={containerRef}>
      <div className="panel-heading">
        <div>
          <h2>Тепловая матрица</h2>
          <p>Пунктуальность по дням. Нажмите на ячейку, чтобы открыть рейсы.</p>
        </div>
        <GroupChooser
          label="Группировка матрицы"
          value={mode}
          onChange={onModeChange}
        />
      </div>
      <div className="matrix-toolbar">
        <span>Доля прибытий в допуске ±{tolerance} мин</span>
        <div className="week-selector" aria-label="Неделя матрицы">
          <button
            aria-label="Предыдущая неделя"
            disabled={week === 0}
            onClick={() => setWeek(week - 1)}
          >
            <ChevronLeft size={16} />
          </button>
          <span aria-live="polite">
            {week * 7 + 1}–{Math.min((week + 1) * 7, monthDays(month).length)}{" "}
            {dateLabel(month, 1, { month: "long", day: "numeric" }).replace(
              /^1\s+/,
              "",
            )}
          </span>
          <button
            aria-label="Следующая неделя"
            disabled={week + 1 === weeks}
            onClick={() => setWeek(week + 1)}
          >
            <ChevronRight size={16} />
          </button>
        </div>
      </div>
      {!rows.length ? (
        <p className="empty-panel">Для выбранных фильтров нет данных.</p>
      ) : visibleDays.length ? (
        <div className="matrix-scroll">
          <table className="matrix-table">
            <thead>
              <tr>
                <th scope="col">
                  {mode === "route" ? "Маршрут" : "Остановка"}
                </th>
                {visibleDays.map((day) => (
                  <th scope="col" key={day}>
                    <span>
                      {dateLabel(month, day, {
                        day: "numeric",
                        month: "short",
                      })}
                    </span>
                    <small>{dateLabel(month, day, { weekday: "short" })}</small>
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {rows.map((row) => (
                <tr key={row.id}>
                  <th scope="row">
                    <span className="matrix-row-name">
                      {mode === "route" && (
                        <span className="route-number">{row.number}</span>
                      )}
                      {row.name}
                    </span>
                  </th>
                  {visibleDays.map((day) => {
                    const cellTrips = cells.get(`${day}:${row.id}`) ?? [];
                    const { rate, count } = summarize(cellTrips);
                    const date = dateLabel(month, day, {
                      day: "numeric",
                      month: "long",
                    });
                    const heading =
                      mode === "route" && row.name !== `Маршрут №${row.number}`
                        ? `Маршрут №${row.number} · ${row.name}`
                        : row.name;
                    const description = `${heading}, ${date}: ${rate === null ? "нет данных" : `${percent(rate)} в графике, ${count} событий в расчёте`}`;
                    return (
                      <td key={day}>
                        <button
                          className={`heat-cell ${heatLevel(rate)}`}
                          title={description}
                          aria-label={description}
                          onClick={() =>
                            onSelect({ heading, date, trips: cellTrips })
                          }
                        >
                          {percent(rate)}
                        </button>
                      </td>
                    );
                  })}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ) : (
        <p className="empty-panel">
          В этой части месяца нет дней выбранного типа.
        </p>
      )}
      <div className="matrix-legend">
        <span>В графике</span>
        {legend.map(([tone, label]) => (
          <span key={tone}>
            <i className={tone} />
            {label}
          </span>
        ))}
      </div>
    </section>
  );
}
