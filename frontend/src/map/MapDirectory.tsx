import { BusFront, ChevronLeft, ChevronRight, MapPin, X } from "lucide-react";
import { useState, type CSSProperties, type Ref } from "react";
import { percent } from "../analytics/format";
import { heatLevel } from "../analytics/metrics";
import type { Group } from "../analytics/model";
import type { MapRoute, MapStop, RouteDirection } from "../transport/model";
import { DirectionFilter } from "./DirectionFilter";
import { heatTones } from "./heatTones";
import type { MapLayer } from "./types";

export function MapDirectory({
  directory,
  mode,
  onDirectoryMode,
  displayLayer,
  selectedRoute,
  selectedStop,
  selectedDirection,
  onDirection,
  showMetrics,
  routeRates,
  stopRates,
  routes,
  visibleRoutes,
  visibleStops,
  frameAll,
  onSelect,
  onClearRoute,
  onClearStop,
  onCloseDirectory,
}: {
  directory: Ref<HTMLElement>;
  mode: Group;
  onDirectoryMode: (mode: Group) => void;
  displayLayer: MapLayer;
  selectedRoute?: MapRoute;
  selectedStop?: MapStop;
  selectedDirection?: RouteDirection;
  onDirection: (id: string) => void;
  showMetrics: boolean;
  routeRates: ReadonlyMap<number, number | null>;
  stopRates: ReadonlyMap<number, number | null>;
  routes: MapRoute[];
  visibleRoutes: MapRoute[];
  visibleStops: MapStop[];
  frameAll: boolean;
  onSelect: (group: Group, id: string) => void;
  onClearRoute: () => void;
  onClearStop: () => void;
  onCloseDirectory: () => void;
}) {
  const [page, setPage] = useState(0);
  const stopsPerPage = 48;
  const pages = Math.max(1, Math.ceil(visibleStops.length / stopsPerPage));
  const activePage = Math.min(page, pages - 1);
  const stopsOnPage = visibleStops.slice(
    activePage * stopsPerPage,
    (activePage + 1) * stopsPerPage,
  );

  return (
    <aside
      className="floating-panel map-directory"
      id="map-objects"
      ref={directory}
      aria-labelledby="objects-title"
    >
      <div className="floating-panel-heading">
        <h2 id="objects-title">Маршруты и остановки</h2>
        <button
          className="map-icon-button"
          aria-label="Закрыть список"
          onClick={onCloseDirectory}
        >
          <X size={17} />
        </button>
      </div>
      <div className="map-directory-header">
        <div className="map-tabs" role="group" aria-label="Объекты карты">
          <button
            aria-pressed={mode === "route"}
            onClick={() => onDirectoryMode("route")}
          >
            <BusFront size={17} /> Маршруты
          </button>
          <button
            aria-pressed={mode === "stop"}
            onClick={() => {
              setPage(0);
              onDirectoryMode("stop");
            }}
          >
            <MapPin size={17} /> Остановки
          </button>
        </div>
        {selectedStop ? (
          <div className="map-selection">
            <div>
              <small>Выбрана остановка</small>
              <strong>{selectedStop.label ?? selectedStop.name}</strong>
              {showMetrics && (
                <span>
                  {percent(stopRates.get(selectedStop.id) ?? null)} в графике
                </span>
              )}
            </div>
            <button
              className="map-icon-button"
              aria-label="Снять выбор остановки"
              onClick={onClearStop}
            >
              <X size={16} />
            </button>
          </div>
        ) : (
          selectedRoute && (
            <div className="map-selection">
              <div>
                <small>Выбран маршрут №{selectedRoute.number}</small>
                <strong>{selectedRoute.name}</strong>
              </div>
              <button
                className="map-icon-button"
                aria-label="Снять выбор маршрута"
                onClick={onClearRoute}
              >
                <X size={16} />
              </button>
            </div>
          )
        )}
        {selectedRoute && (
          <DirectionFilter
            directions={selectedRoute.directions}
            value={selectedDirection?.id ?? ""}
            onChange={onDirection}
          />
        )}
      </div>
      {mode === "route" ? (
        <ul className="map-directory-list">
          {visibleRoutes.map((route) => {
            const rate = routeRates.get(route.id) ?? null;
            return (
              <li key={route.id}>
                <button
                  aria-pressed={selectedRoute?.id === route.id}
                  onClick={() =>
                    selectedRoute?.id === route.id
                      ? onClearRoute()
                      : onSelect("route", String(route.id))
                  }
                >
                  <span
                    className="map-route-number"
                    style={
                      {
                        "--route-color":
                          displayLayer === "route"
                            ? heatTones[heatLevel(rate)].color
                            : route.color,
                      } as CSSProperties
                    }
                  >
                    {route.number}
                  </span>
                  <span className="map-item-name">
                    {route.name}
                    {route.stopIds && (
                      <small>Остановок: {route.stopIds.length}</small>
                    )}
                  </span>
                  {rate !== null && (
                    <strong title="Доля прибытий в графике">
                      {percent(rate)}
                    </strong>
                  )}
                  <ChevronRight size={15} aria-hidden="true" />
                </button>
              </li>
            );
          })}
        </ul>
      ) : (
        <ul className="map-directory-list">
          {stopsOnPage.map((stop) => {
            const serving = routes.filter((route) =>
              route.stopIds?.includes(stop.id),
            );
            return (
              <li key={stop.id}>
                <button
                  aria-pressed={selectedStop?.id === stop.id}
                  onClick={() =>
                    selectedStop?.id === stop.id
                      ? onClearStop()
                      : onSelect("stop", String(stop.id))
                  }
                >
                  <span className="map-stop-symbol">
                    <MapPin size={16} aria-hidden="true" />
                  </span>
                  <span className="map-item-name">
                    {stop.label ?? stop.name}
                    {serving.length > 0 && (
                      <small>
                        № {serving.map(({ number }) => number).join(", ")}
                      </small>
                    )}
                  </span>
                  {showMetrics && (
                    <strong title="Доля прибытий в графике">
                      {percent(stopRates.get(stop.id) ?? null)}
                    </strong>
                  )}
                  <ChevronRight size={15} aria-hidden="true" />
                </button>
              </li>
            );
          })}
        </ul>
      )}
      {mode === "stop" && pages > 1 && (
        <div className="map-directory-pages" aria-label="Страницы остановок">
          <button
            className="map-icon-button"
            aria-label="Предыдущая страница остановок"
            disabled={activePage === 0}
            onClick={(event) => {
              setPage(activePage - 1);
              event.currentTarget.closest("aside")?.scrollTo({ top: 0 });
            }}
          >
            <ChevronLeft size={15} />
          </button>
          <span aria-live="polite">
            {activePage + 1} из {pages}
          </span>
          <button
            className="map-icon-button"
            aria-label="Следующая страница остановок"
            disabled={activePage + 1 === pages}
            onClick={(event) => {
              setPage(activePage + 1);
              event.currentTarget.closest("aside")?.scrollTo({ top: 0 });
            }}
          >
            <ChevronRight size={15} />
          </button>
        </div>
      )}
      {mode === "route" && visibleRoutes.length === 0 && (
        <p className="map-directory-footer">Список маршрутов пуст.</p>
      )}
      {mode === "stop" && visibleStops.length === 0 && (
        <p className="map-directory-footer">Список остановок пуст.</p>
      )}
      {mode === "route" &&
        !showMetrics &&
        !frameAll &&
        visibleRoutes.length > 0 && (
          <p className="map-directory-footer">
            Выбери маршрут, чтобы увидеть его на карте.
          </p>
        )}
    </aside>
  );
}
