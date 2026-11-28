import { RotateCcw } from "lucide-react";
import type { TransportNetworkState } from "../transport/useTransportNetwork";

export function ApiStatus({
  api,
  routeLabel,
}: {
  api: TransportNetworkState;
  routeLabel?: string;
}) {
  const {
    stations,
    routes,
    selectedDetails,
    pending,
    failed,
    retryCatalog,
    retryRoute,
  } = api;
  const catalogErrors = [
    stations?.error && `Остановки: ${stations.error}`,
    routes?.error && `Маршруты: ${routes.error}`,
  ]
    .filter(Boolean)
    .join(" · ");
  let title = "";
  let detail = "";
  let retry: (() => void) | undefined;
  if (catalogErrors) {
    title = "Не удалось загрузить данные";
    detail = catalogErrors;
    retry = retryCatalog;
  } else if (!stations || !routes) {
    title = "Загружаем маршруты и остановки…";
  } else if (!stations.data?.length && !routes.data?.length) {
    title = "Справочники пока пусты";
    detail = "API не вернул маршруты и остановки.";
    retry = retryCatalog;
  } else if (pending) {
    title = `Загружаем маршруты · осталось ${pending}`;
  } else if (failed) {
    title = `Не удалось загрузить маршруты: ${failed}`;
    retry = retryRoute;
  } else if (routeLabel && !selectedDetails) {
    title = `Загружаем маршрут №${routeLabel}…`;
  } else if (routeLabel && selectedDetails?.error) {
    title = `Не удалось загрузить маршрут №${routeLabel}`;
    detail = selectedDetails.error;
    retry = retryRoute;
  } else if (
    routeLabel &&
    selectedDetails?.data &&
    !selectedDetails.data.directions.some(({ path }) => path.length > 1)
  ) {
    title = `Для маршрута №${routeLabel} нет линии`;
    detail = "В ответе API нет линии пассажирского направления.";
  }
  if (!title) return null;
  return (
    <aside className="api-status">
      <div role="status">
        <strong>{title}</strong>
        {detail && <p>{detail}</p>}
      </div>
      {retry && (
        <button onClick={retry}>
          <RotateCcw size={14} aria-hidden="true" /> Обновить
        </button>
      )}
    </aside>
  );
}
