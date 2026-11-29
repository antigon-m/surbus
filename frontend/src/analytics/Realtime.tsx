import { ChevronLeft, ChevronRight, RadioTower, X } from "lucide-react";
import { useEffect, useMemo, useState } from "react";
import type { MapNetwork } from "../transport/model";
import { fetchRealtime, type RealtimeResult } from "./real";

type RealtimeState =
  | { status: "loading" }
  | { status: "ready"; result: RealtimeResult }
  | { status: "error" };

interface Loaded {
  key: string | null;
  value: RealtimeState;
}

const loading: RealtimeState = { status: "loading" };
const rowsPerPage = 6;

const decimal = new Intl.NumberFormat("ru-RU", { maximumFractionDigits: 1 });

const statusNames: Record<string, string> = {
  late: "опаздывает",
  early: "раньше плана",
  onTime: "в графике",
};

function clock(minutes: number) {
  const hour = Math.floor(minutes / 60) % 24;
  return `${String(hour).padStart(2, "0")}:${String(minutes % 60).padStart(2, "0")}`;
}

function predictedClock(value: string) {
  return value.slice(11, 16);
}

function deviation(value: number | null) {
  if (value === null) return "—";
  return `${value > 0 ? "+" : ""}${decimal.format(value)} мин`;
}

/**
 * Сверка живых прогнозов портала с расписанием.
 *
 * Показывает текущее отклонение транспорта до появления GPS-наблюдений за
 * сегодня: прогнозы обновляются порталом, а норма прибытия берётся из
 * эталонного расписания.
 */
export function Realtime({
  routeId,
  network,
  deviceCode,
  onClearDevice,
}: {
  routeId: string;
  network: MapNetwork;
  deviceCode: string;
  onClearDevice: () => void;
}) {
  const [state, setState] = useState<Loaded>({ key: null, value: loading });
  const [page, setPage] = useState(0);

  useEffect(() => {
    const controller = new AbortController();
    void fetchRealtime(routeId, controller.signal).then(
      (result) => {
        if (!controller.signal.aborted)
          setState({ key: routeId, value: { status: "ready", result } });
      },
      () => {
        if (!controller.signal.aborted)
          setState({ key: routeId, value: { status: "error" } });
      },
    );
    return () => controller.abort();
  }, [routeId]);

  const current: RealtimeState = state.key === routeId ? state.value : loading;

  const stops = useMemo(
    () =>
      new Map(
        network.stops.map(
          (stop) => [stop.id, stop.label ?? stop.name] as const,
        ),
      ),
    [network],
  );

  const items = useMemo(() => {
    const result = current.status === "ready" ? current.result.items : [];
    return deviceCode
      ? result.filter((item) => item.deviceCode === deviceCode)
      : result;
  }, [current, deviceCode]);
  const pages = Math.max(1, Math.ceil(items.length / rowsPerPage));
  const activePage = Math.min(page, pages - 1);
  const pageItems = items.slice(
    activePage * rowsPerPage,
    (activePage + 1) * rowsPerPage,
  );

  return (
    <section className="panel realtime" id="realtime">
      <div className="panel-heading">
        <div>
          <h2>
            <RadioTower size={17} aria-hidden="true" /> Прогнозы в реальном
            времени
          </h2>
          <p>
            {deviceCode
              ? `Только прогнозы автобуса ${deviceCode}.`
              : "Свежие прогнозы портала в сверке с плановым расписанием."}
          </p>
        </div>
        {deviceCode && (
          <button
            type="button"
            className="realtime-filter"
            onClick={onClearDevice}
          >
            Автобус {deviceCode}
            <X size={13} aria-hidden="true" />
          </button>
        )}
      </div>
      {current.status === "loading" ? (
        <p className="empty-panel">Загружаем прогнозы…</p>
      ) : current.status === "error" ? (
        <p className="empty-panel">Не удалось получить прогнозы портала.</p>
      ) : !current.result.available ? (
        <p className="empty-panel">
          {current.result.stale
            ? "Все прогнозы устарели — обновление ещё не пришло."
            : "Сейчас нет свежих прогнозов по выбранным фильтрам."}
        </p>
      ) : !items.length ? (
        <p className="empty-panel">
          Нет свежих прогнозов для выбранного автобуса.
          <button
            type="button"
            className="realtime-clear"
            onClick={onClearDevice}
          >
            Показать все автобусы
          </button>
        </p>
      ) : (
        <div className="matrix-scroll">
          <table className="realtime-table">
            <thead>
              <tr>
                <th scope="col">Маршрут</th>
                <th scope="col">Автобус</th>
                <th scope="col">Остановка</th>
                <th scope="col">Прибытие</th>
                <th scope="col">План</th>
                <th scope="col">Отклонение</th>
              </tr>
            </thead>
            <tbody>
              {pageItems.map((item) => (
                <tr
                  key={`${item.routeId}-${item.deviceCode}-${item.stationId}`}
                >
                  <td>
                    <span className="route-number">{item.routeNumber}</span>
                  </td>
                  <td>
                    <span className="realtime-device" title={item.deviceCode}>
                      {item.deviceCode}
                    </span>
                  </td>
                  <td>
                    {stops.get(item.stationId) ?? `Остановка ${item.stationId}`}
                  </td>
                  <td>{predictedClock(item.predictedAt)}</td>
                  <td>{item.plan === null ? "—" : clock(item.plan)}</td>
                  <td>
                    <span
                      className={`realtime-status ${item.status ?? "unknown"}`}
                      title={item.status ? statusNames[item.status] : undefined}
                    >
                      {deviation(item.deviation)}
                    </span>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
          {pages > 1 && (
            <div className="realtime-pages" aria-label="Страницы прогнозов">
              <button
                type="button"
                aria-label="Предыдущая страница прогнозов"
                disabled={activePage === 0}
                onClick={() => setPage(activePage - 1)}
              >
                <ChevronLeft size={15} />
              </button>
              <span aria-live="polite">
                {activePage + 1} из {pages}
              </span>
              <button
                type="button"
                aria-label="Следующая страница прогнозов"
                disabled={activePage + 1 === pages}
                onClick={() => setPage(activePage + 1)}
              >
                <ChevronRight size={15} />
              </button>
            </div>
          )}
          <p className="realtime-note">
            Прогнозов: {items.length}
            {deviceCode ? " для выбранного автобуса" : ""}
            {current.result.forecasts > current.result.items.length
              ? ` · показаны первые ${current.result.items.length}`
              : ""}
            {current.result.stale ? `, устарело: ${current.result.stale}` : ""}.
            Окно свежести — {current.result.windowMinutes} мин.
          </p>
        </div>
      )}
    </section>
  );
}
