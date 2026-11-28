import { LocateFixed, Minus, Plus } from "lucide-react";
import { useMemo, useRef } from "react";
import L from "leaflet";
import { ratesBy, tolerance } from "../analytics/metrics";
import type { Group, Trip } from "../analytics/model";
import type { MapNetwork } from "../transport/model";
import type { LiveVehicle } from "../transport/useLiveVehicles";
import { fitMap } from "./fitMap";
import { heatTones } from "./heatTones";
import { MapDirectory } from "./MapDirectory";
import type { MapLayer, MapPanel } from "./types";
import { cityBounds, useLeafletMap } from "./useLeafletMap";
import { useMapViewport } from "./useMapViewport";
import { useNetworkLayer } from "./useNetworkLayer";
import { useVehicleLayer } from "./useVehicleLayer";

interface CityMapProps {
  transport: MapNetwork;
  showMetrics: boolean;
  drawAll: boolean;
  activePanel: MapPanel | null;
  frameAll: boolean;
  vehicles: LiveVehicle[];
  staleVehicles: boolean;
  routeId: string;
  stopId: string;
  trips: Trip[];
  layer: MapLayer;
  periodLabel: string;
  showDirectory: boolean;
  directoryMode: Group;
  onDirectoryMode: (mode: Group) => void;
  onSelect: (group: Group, id: string) => void;
  onClearRoute: () => void;
  onClearStop: () => void;
  onCloseDirectory: () => void;
}

export function CityMap({
  transport: { routes, stops },
  showMetrics,
  drawAll,
  activePanel,
  frameAll,
  vehicles,
  staleVehicles,
  routeId,
  stopId,
  trips,
  layer: displayLayer,
  periodLabel,
  showDirectory,
  directoryMode: mode,
  onDirectoryMode,
  onSelect,
  onClearRoute,
  onClearStop,
  onCloseDirectory,
}: CityMapProps) {
  const directory = useRef<HTMLElement>(null);

  const { host, map, network, missingBase } = useLeafletMap(directory);
  const selectedRoute = routes.find((route) => String(route.id) === routeId);
  const selectedStop = stops.find((stop) => String(stop.id) === stopId);
  const [stopLat, stopLng] = selectedStop?.position ?? [];
  const selectedPaths = selectedRoute?.paths;
  const selectedStopIds = selectedRoute?.stopIds;
  const visibleStops = useMemo(
    () =>
      selectedStopIds
        ? stops.filter((stop) => selectedStopIds.includes(stop.id))
        : stops,
    [selectedStopIds, stops],
  );
  const visibleRoutes =
    selectedStop && routes.some((route) => route.stopIds !== null)
      ? routes.filter((route) => route.stopIds?.includes(selectedStop.id))
      : routes;
  const routeRates = useMemo(
    () =>
      ratesBy(
        stopId ? trips.filter((trip) => trip.stop === Number(stopId)) : trips,
        "route",
      ),
    [trips, stopId],
  );
  const stopRates = useMemo(
    () =>
      ratesBy(
        routeId
          ? trips.filter((trip) => trip.route === Number(routeId))
          : trips,
        "stop",
      ),
    [trips, routeId],
  );
  const overviewBounds = useMemo(() => {
    if (!frameAll) return cityBounds;
    const bounds = L.latLngBounds(routes.flatMap(({ paths }) => paths.flat()));
    return bounds.isValid() ? bounds : cityBounds;
  }, [frameAll, routes]);

  useNetworkLayer({
    network,
    selectedRoute,
    selectedStop,
    displayLayer,
    routeRates,
    stopRates,
    onSelect,
    routes,
    visibleStops,
    drawAll,
  });
  useVehicleLayer(map, vehicles, staleVehicles);
  useMapViewport({
    map,
    host,
    directory,
    selectedPaths,
    showDirectory,
    overviewBounds,
    stopId,
    stopLat,
    stopLng,
    activePanel,
  });

  return (
    <section
      className="city-map"
      id="city-map"
      aria-label="Карта маршрутов Сургута"
    >
      <div className="map-canvas">
        <div
          className="leaflet-host"
          ref={host}
          aria-label="Интерактивная карта Сургута"
        />
        {displayLayer !== "scheme" && (
          <section
            className="map-heat-legend"
            aria-label="Легенда теплового слоя"
          >
            <strong>Прибытия в допуске ±{tolerance} мин</strong>
            <small>Тестовая статистика · {periodLabel}</small>
            <div>
              {Object.values(heatTones).map(({ color, label }) => (
                <span key={label}>
                  <i style={{ background: color }} />
                  {label}
                </span>
              ))}
            </div>
          </section>
        )}
        <div className="map-controls" aria-label="Управление картой">
          <button
            aria-label="Приблизить карту"
            onClick={() => map.current?.zoomIn()}
          >
            <Plus size={17} />
          </button>
          <button
            aria-label="Отдалить карту"
            onClick={() => map.current?.zoomOut()}
          >
            <Minus size={17} />
          </button>
          <button
            aria-label="Показать весь город"
            onClick={() => {
              if (map.current)
                fitMap(map.current, overviewBounds, directory.current);
            }}
          >
            <LocateFixed size={17} />
          </button>
        </div>
        {missingBase && (
          <p className="map-unavailable">
            Подложка недоступна. Маршруты и остановки доступны.
          </p>
        )}
      </div>
      {showDirectory && (
        <MapDirectory
          directory={directory}
          mode={mode}
          onDirectoryMode={onDirectoryMode}
          displayLayer={displayLayer}
          selectedRoute={selectedRoute}
          selectedStop={selectedStop}
          showMetrics={showMetrics}
          routeRates={routeRates}
          stopRates={stopRates}
          routes={routes}
          visibleRoutes={visibleRoutes}
          visibleStops={visibleStops}
          frameAll={frameAll}
          onSelect={onSelect}
          onClearRoute={onClearRoute}
          onClearStop={onClearStop}
          onCloseDirectory={onCloseDirectory}
        />
      )}
    </section>
  );
}
