import type { LiveVehiclesState } from "../transport/useLiveVehicles";

const vehicleTime = new Intl.DateTimeFormat("ru-RU", {
  timeZone: "Asia/Yekaterinburg",
  hour: "2-digit",
  minute: "2-digit",
  second: "2-digit",
});

export function VehicleStatus({
  live,
  count,
}: {
  live?: LiveVehiclesState;
  count: number;
}) {
  return (
    <aside
      className="vehicle-status"
      aria-label="Обновление координат автобусов"
    >
      <strong>
        {live?.loading
          ? "Загружаем автобусы…"
          : live?.error
            ? "Ошибка обновления автобусов"
            : !count
              ? "Нет координат автобусов"
              : live?.stale
                ? `Последние известные позиции · ${count}`
                : `Автобусы на карте · ${count}`}
      </strong>
      {!live && <p>Симуляция движения</p>}
      {live?.freshest ? <p>GPS · {vehicleTime.format(live.freshest)}</p> : null}
      {live?.checkedAt ? (
        <p>Проверено · {vehicleTime.format(live.checkedAt)}</p>
      ) : null}
      {live?.stale && count > 0 && !live.error && (
        <p>API пока не передаёт свежие координаты.</p>
      )}
    </aside>
  );
}
