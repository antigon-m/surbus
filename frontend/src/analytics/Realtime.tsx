import { RadioTower } from "lucide-react";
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
}: {
  routeId: string;
  network: MapNetwork;
}) {
  const [state, setState] = useState<Loaded>({ key: null, value: loading });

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

  const current: RealtimeState =
    state.key === routeId ? state.value : loading;

  const stops = useMemo(
    () =>
      new Map(
        network.stops.map((stop) => [stop.id, stop.label ?? stop.name] as const),
      ),
    [network],
  );

  return (
    <section className="panel realtime" id="realtime">
      <div className="panel-heading">
        <div>
          <h2>
            <RadioTower size={17} aria-hidden="true" /> Прогнозы в реальном
            времени
          </h2>
          <p>Свежие прогнозы портала в сверке с плановым расписанием.</p>
        </div>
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
      ) : (
        <div className="matrix-scroll">
          <table className="realtime-table">
            <thead>
              <tr>
                <th scope="col">Маршрут</th>
                <th scope="col">Остановка</th>
                <th scope="col">Прибытие</th>
                <th scope="col">План</th>
                <th scope="col">Отклонение</th>
              </tr>
            </thead>
            <tbody>
              {current.result.items.map((item) => (
                <tr key={`${item.routeId}-${item.deviceCode}-${item.stationId}`}>
                  <td>
                    <span className="route-number">{item.routeNumber}</span>
                  </td>
                  <td>{stops.get(item.stationId) ?? `Остановка ${item.stationId}`}</td>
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
          <p className="realtime-note">
            Прогнозов: {current.result.forecasts}
            {current.result.stale ? `, устарело: ${current.result.stale}` : ""}
            . Окно свежести — {current.result.windowMinutes} мин.
          </p>
        </div>
      )}
    </section>
  );
}
