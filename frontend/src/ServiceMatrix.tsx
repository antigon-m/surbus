import {
  ArrowDown,
  CalendarDays,
  ChevronLeft,
  ChevronRight,
  X,
} from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { percent } from "./Analytics";
import type { MapNetwork } from "./mapNetwork";
import {
  clock,
  dateLabel,
  heatLevel,
  monthDays,
  statusNames,
  summarize,
  tolerance,
  type Group,
  type Trip,
} from "./demo";

const legend = [
  ["critical", "<65%"],
  ["low", "65–79%"],
  ["mid", "80–89%"],
  ["high", "90–100%"],
  ["missing", "Нет данных"],
];
const integer = new Intl.NumberFormat("ru-RU");

export function GroupChooser({
  label,
  value,
  onChange,
}: {
  label: string;
  value: Group;
  onChange: (group: Group) => void;
}) {
  return (
    <div className="segmented" role="group" aria-label={label}>
      <button
        aria-pressed={value === "route"}
        onClick={() => onChange("route")}
      >
        Маршруты
      </button>
      <button aria-pressed={value === "stop"} onClick={() => onChange("stop")}>
        Остановки
      </button>
    </div>
  );
}

export interface Selection {
  heading: string;
  date: string;
  trips: Trip[];
}

export function Matrix({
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
  trips: Trip[];
  network: MapNetwork;
  month: string;
  days: number[];
  mode: Group;
  onModeChange: (group: Group) => void;
  routeId: string;
  stopId: string;
  onSelect: (selection: Selection) => void;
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
    <section className="panel matrix" id="matrix">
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

export function TripDetails({
  network,
  selection,
  onClose,
}: {
  network: MapNetwork;
  selection: Selection;
  onClose: () => void;
}) {
  const dialog = useRef<HTMLDialogElement>(null);
  const [descending, setDescending] = useState(true);
  const stopLabels = new Map(
    network.stops.map(({ id, label, name }) => [id, label ?? name]),
  );
  const routeNumbers = new Map(
    network.routes.map(({ id, number }) => [id, number]),
  );
  const { rate, count } = summarize(selection.trips);
  const sorted = [...selection.trips].sort((a, b) => {
    if (a.deviation === null || b.deviation === null)
      return Number(a.deviation === null) - Number(b.deviation === null);
    return (
      (Math.abs(b.deviation) - Math.abs(a.deviation)) * (descending ? 1 : -1)
    );
  });

  useEffect(() => {
    const element = dialog.current;
    element?.showModal();
    return () => element?.close();
  }, []);

  return (
    <dialog
      ref={dialog}
      className="detail-dialog"
      aria-labelledby="detail-title"
      onCancel={onClose}
      onClick={(event) => {
        if (event.target === event.currentTarget) onClose();
      }}
    >
      <div className="detail-content">
        <header className="detail-header">
          <div>
            <p className="detail-date">
              <CalendarDays size={15} />
              {selection.date}
            </p>
            <h2 id="detail-title">Детализация рейсов</h2>
            <p>{selection.heading}</p>
          </div>
          <button
            className="icon-button"
            aria-label="Закрыть детализацию"
            onClick={onClose}
          >
            <X size={21} />
          </button>
        </header>
        <div className="detail-metrics">
          <div>
            <span>В графике</span>
            <strong>{percent(rate)}</strong>
          </div>
          <div>
            <span>Событий в расчёте</span>
            <strong>{integer.format(count)}</strong>
          </div>
        </div>
        {count === 0 && (
          <p className="detail-empty">
            {sorted.length
              ? "Нет наблюдений GPS для расчёта пунктуальности."
              : "По выбранным фильтрам рейсов нет."}
          </p>
        )}
        {sorted.length > 0 && (
          <div className="detail-table-wrap">
            <table className="detail-table">
              <thead>
                <tr>
                  <th scope="col">Остановка</th>
                  <th scope="col">План</th>
                  <th scope="col">Факт</th>
                  <th scope="col">
                    <button
                      aria-pressed={descending}
                      onClick={() => setDescending(!descending)}
                    >
                      Откл.{" "}
                      <ArrowDown size={13} className={descending ? "" : "up"} />
                    </button>
                  </th>
                  <th scope="col">Статус</th>
                </tr>
              </thead>
              <tbody>
                {sorted.map((trip) => (
                  <tr key={trip.id}>
                    <td>
                      {stopLabels.get(trip.stop)}
                      <small>Маршрут №{routeNumbers.get(trip.route)}</small>
                    </td>
                    <td>{clock(trip.plan)}</td>
                    <td>
                      {trip.deviation === null
                        ? "—"
                        : clock(trip.plan + trip.deviation)}
                    </td>
                    <td>
                      {trip.deviation === null
                        ? "—"
                        : `${trip.deviation > 0 ? "+" : ""}${trip.deviation} мин`}
                    </td>
                    <td>
                      <span className={`status ${trip.status}`}>
                        {statusNames[trip.status]}
                      </span>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </dialog>
  );
}
