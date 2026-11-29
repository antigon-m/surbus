import { ChevronLeft, ChevronRight } from "lucide-react";
import { useState, type Ref } from "react";
import type { MapNetwork } from "../transport/model";
import { GroupChooser } from "./GroupChooser";
import { dateLabel, monthDays } from "./calendar";
import { heatLevel, tolerance } from "./metrics";
import { percent } from "./format";
import type { Group, Trip, TripSelection } from "./model";
import { cellKey } from "./period";
import type { AnalyticsReport } from "./report";

const legend = [
  ["critical", "<65%"],
  ["low", "65–79%"],
  ["mid", "80–89%"],
  ["high", "90–100%"],
  ["missing", "Нет данных"],
];
const rowsPerPage = 32;
const sorts = [
  ["name", "По названию"],
  ["deviation", "|Отклонение|"],
] as const;
type RowSort = (typeof sorts)[number][0];

/** Модуль среднего отклонения: строки без данных уходят в конец. */
function deviationKey(value: number | null | undefined) {
  return value === null || value === undefined ? -1 : Math.abs(value);
}

export function Matrix({
  containerRef,
  report,
  getTrips,
  loadTrips,
  network,
  month,
  days,
  focusDay,
  mode,
  onModeChange,
  routeId,
  stopId,
  onSelect,
}: {
  containerRef: Ref<HTMLElement>;
  report: AnalyticsReport;
  getTrips: (group: Group, id: number, day: number) => Trip[];
  loadTrips?: (group: Group, id: number, day: number) => Promise<Trip[]>;
  network: MapNetwork;
  month: string;
  days: number[];
  focusDay: number;
  mode: Group;
  onModeChange: (group: Group) => void;
  routeId: string;
  stopId: string;
  onSelect: (selection: TripSelection) => void;
}) {
  const weeks = Math.ceil(monthDays(month).length / 7);
  const initialWeek = Math.max(
    0,
    Math.min(weeks - 1, Math.floor((Math.max(1, focusDay) - 1) / 7)),
  );
  const [week, setWeek] = useState(initialWeek);
  const [page, setPage] = useState(0);
  const [sortBy, setSortBy] = useState<RowSort>("name");
  const [pageSize, setPageSize] = useState(rowsPerPage);
  const visibleDays = days.filter(
    (day) => day > week * 7 && day <= (week + 1) * 7,
  );
  const baseRows = (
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
  ).filter(({ id }) => report.ranking[mode].has(id));
  const rows = [...baseRows].sort((a, b) =>
    sortBy === "deviation"
      ? deviationKey(report.ranking[mode].get(b.id)?.average) -
          deviationKey(report.ranking[mode].get(a.id)?.average) ||
        a.name.localeCompare(b.name, "ru")
      : a.name.localeCompare(b.name, "ru"),
  );
  const pages = Math.max(1, Math.ceil(rows.length / pageSize));
  const activePage = Math.min(page, pages - 1);
  const pageRows = rows.slice(
    activePage * pageSize,
    (activePage + 1) * pageSize,
  );
  const cellDates = visibleDays.map((day) => ({
    day,
    date: dateLabel(month, day, { day: "numeric", month: "long" }),
  }));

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
          onChange={(group) => {
            setPage(0);
            onModeChange(group);
          }}
        />
      </div>
      <div className="matrix-toolbar">
        <span>Доля прибытий в допуске ±{tolerance} мин</span>
        <div className="matrix-controls">
          <label className="matrix-control">
            <span>Топ</span>
            <input
              type="number"
              min={5}
              max={200}
              value={pageSize}
              onChange={(event) => {
                setPageSize(
                  Math.min(200, Math.max(5, Number(event.target.value) || 5)),
                );
                setPage(0);
              }}
              aria-label="Сколько строк показывать на странице"
            />
          </label>
          <label className="matrix-control">
            <span>Сортировка</span>
            <select
              value={sortBy}
              onChange={(event) => {
                setSortBy(event.target.value as RowSort);
                setPage(0);
              }}
              aria-label="Порядок строк матрицы"
            >
              {sorts.map(([id, label]) => (
                <option key={id} value={id}>
                  {label}
                </option>
              ))}
            </select>
          </label>
        </div>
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
                  <th
                    scope="col"
                    key={day}
                    className={day === focusDay ? "focus-day" : undefined}
                  >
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
              {pageRows.map((row) => (
                <tr key={row.id}>
                  <th scope="row">
                    <span className="matrix-row-name">
                      {mode === "route" && (
                        <span className="route-number">{row.number}</span>
                      )}
                      {row.name}
                    </span>
                  </th>
                  {cellDates.map(({ day, date }) => {
                    const cell = report.cells[mode].get(cellKey(day, row.id));
                    const rate = cell?.rate ?? null;
                    const count = cell?.count ?? 0;
                    const heading =
                      mode === "route" && row.name !== `Маршрут №${row.number}`
                        ? `Маршрут №${row.number} · ${row.name}`
                        : row.name;
                    const description = `${heading}, ${date}: ${rate === null ? "нет данных" : `${percent(rate)} в графике, ${count} событий в расчёте`}`;
                    return (
                      <td
                        key={day}
                        className={
                          day === focusDay ? "focus-day-cell" : undefined
                        }
                      >
                        <button
                          className={`heat-cell ${heatLevel(rate)}`}
                          title={description}
                          aria-label={description}
                          onClick={() =>
                            onSelect({
                              heading,
                              date,
                              trips: getTrips(mode, row.id, day),
                              load: loadTrips
                                ? () => loadTrips(mode, row.id, day)
                                : undefined,
                            })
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
      {pages > 1 && visibleDays.length > 0 && (
        <div
          className="matrix-pagination week-selector"
          aria-label="Страницы матрицы"
        >
          <button
            aria-label="Предыдущая страница"
            disabled={activePage === 0}
            onClick={(event) => {
              setPage(activePage - 1);
              event.currentTarget
                .closest("section")
                ?.scrollIntoView({ block: "start" });
            }}
          >
            <ChevronLeft size={16} />
          </button>
          <span aria-live="polite">
            {activePage + 1} из {pages}
          </span>
          <button
            aria-label="Следующая страница"
            disabled={activePage + 1 === pages}
            onClick={(event) => {
              setPage(activePage + 1);
              event.currentTarget
                .closest("section")
                ?.scrollIntoView({ block: "start" });
            }}
          >
            <ChevronRight size={16} />
          </button>
        </div>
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
