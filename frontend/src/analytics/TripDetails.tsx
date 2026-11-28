import { ArrowDown, CalendarDays, X } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import type { MapNetwork } from "../transport/model";
import { clock } from "./calendar";
import { percent } from "./format";
import { summarize } from "./metrics";
import { statusNames } from "./model";
import type { Selection } from "./ServiceMatrix";

const integer = new Intl.NumberFormat("ru-RU");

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
