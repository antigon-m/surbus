import {
  BusFront,
  ChevronRight,
  LocateFixed,
  MapPin,
  Minus,
  Plus,
  X,
} from "lucide-react";
import {
  useEffect,
  useMemo,
  useRef,
  useState,
  type CSSProperties,
} from "react";
import L from "leaflet";
import "leaflet/dist/leaflet.css";
import { percent } from "./Analytics";
import { demoNetwork, type MapNetwork, type MapStop } from "./mapNetwork";
import { heatLevel, tolerance, type Group, type Trip } from "./demo";
import type { LiveVehicle } from "./liveVehicles";
import "./map.css";

export type MapLayer = "scheme" | Group;

interface CityMapProps {
  transport: MapNetwork;
  showMetrics: boolean;
  drawAll: boolean;
  activePanel: "objects" | "settings" | "analytics" | null;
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

const heatTones = {
  critical: { color: "#bd3844", label: "<65%" },
  low: { color: "#c6760d", label: "65–79%" },
  mid: { color: "#839222", label: "80–89%" },
  high: { color: "#13856c", label: "90–100%" },
  missing: { color: "#6a7485", label: "Нет данных" },
};

function ratesBy(trips: Trip[], group: Group) {
  const counts = new Map<number, { total: number; onTime: number }>();
  for (const trip of trips) {
    if (trip.status === "missing") continue;
    const id = trip[group];
    const count = counts.get(id) ?? { total: 0, onTime: 0 };
    count.total++;
    if (trip.status === "onTime") count.onTime++;
    counts.set(id, count);
  }
  return new Map(
    Array.from(counts, ([id, count]) => [
      id,
      Math.round((count.onTime / count.total) * 100),
    ]),
  );
}

const cityBounds = L.latLngBounds(
  demoNetwork.routes.flatMap(({ paths }) => paths.flat()),
).pad(0.13);

function fitMap(
  map: L.Map,
  bounds: L.LatLngBounds,
  directory: HTMLElement | null,
) {
  const compact = map.getSize().x < 720;
  const cover = directory?.getBoundingClientRect();
  map.fitBounds(bounds, {
    paddingTopLeft: compact ? [21, 84] : [42, 86],
    paddingBottomRight: compact
      ? [35, cover ? cover.height + 39 : 85]
      : [cover ? cover.width + 51 : 94, 86],
    maxZoom: 14,
    animate: false,
  });
}

function stopMarker(
  stop: MapStop,
  active: boolean,
  muted: boolean,
  rate?: number | null,
) {
  const dot = document.createElement("span");
  const label = document.createElement("span");
  const stopLabel = stop.label ?? stop.name;
  const title = `Остановка «${stopLabel}»`;
  if (rate === undefined) {
    dot.className = `stop-marker-dot${active ? " is-active" : ""}`;
    label.textContent = stopLabel;
  } else {
    dot.className = `stop-heat-dot${active ? " is-active" : ""}`;
    dot.style.setProperty("--heat-color", heatTones[heatLevel(rate)].color);
    dot.textContent = percent(rate);
    label.textContent = `${stopLabel}: ${rate === null ? "нет данных" : `${percent(rate)} в графике`}`;
  }
  const marker = L.marker(stop.position, {
    icon: L.divIcon({
      className: `stop-marker${muted ? " is-muted" : ""}`,
      html: dot,
      iconSize: rate === undefined ? [27, 27] : [50, 50],
      iconAnchor: rate === undefined ? [13, 13] : [25, 25],
    }),
    title: rate === undefined ? title : label.textContent,
    alt: title,
    zIndexOffset: active ? 1000 : muted ? -200 : 0,
  }).bindTooltip(label, {
    direction: "top",
    offset: [0, rate === undefined ? -12 : -23],
    className: "stop-tooltip",
    permanent: active,
  });
  marker.on("add", () => {
    marker
      .getElement()
      ?.setAttribute(
        "aria-label",
        rate === undefined ? title : label.textContent,
      );
  });
  return marker;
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
  const host = useRef<HTMLDivElement>(null);
  const map = useRef<L.Map>(null);
  const network = useRef<L.LayerGroup>(null);
  const directory = useRef<HTMLElement>(null);
  const vehicleMarkers = useRef(
    new Map<string, { marker: L.Marker; badge: HTMLElement }>(),
  );
  const [missingBase, setMissingBase] = useState(false);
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

  useEffect(() => {
    if (!host.current) return;
    const instance = L.map(host.current, {
      zoomControl: false,
      scrollWheelZoom: true,
      minZoom: 6,
      maxZoom: 16,
      zoomSnap: 0.25,
      fadeAnimation: false,
    });
    instance.attributionControl.setPrefix(false);
    const tiles = L.tileLayer(
      "https://tile.openstreetmap.org/{z}/{x}/{y}.png",
      {
        attribution:
          '<a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noopener noreferrer">© OpenStreetMap</a>',
        className: "city-basemap-layer",
        maxZoom: 16,
      },
    );
    let loadedTiles = 0;
    tiles.on("loading", () => {
      loadedTiles = 0;
    });
    tiles.on("tileload", () => {
      loadedTiles++;
      setMissingBase(false);
    });
    tiles.on("load", () => setMissingBase(loadedTiles === 0));
    tiles.addTo(instance);
    L.control
      .scale({ imperial: false, position: "bottomleft" })
      .addTo(instance);
    map.current = instance;
    network.current = L.layerGroup().addTo(instance);
    fitMap(instance, cityBounds, directory.current);
    const markers = vehicleMarkers.current;
    return () => {
      markers.clear();
      instance.remove();
      map.current = null;
      network.current = null;
    };
  }, []);

  useEffect(() => {
    const layer = network.current;
    if (!layer) return;
    layer.clearLayers();

    const ordered = selectedRoute
      ? [...routes.filter(({ id }) => id !== selectedRoute.id), selectedRoute]
      : routes;
    for (const route of ordered) {
      const { color: routeColor, paths } = route;
      if (!paths.length || (!drawAll && route.id !== selectedRoute?.id))
        continue;
      const anchor = route.label ?? paths[0][Math.floor(paths[0].length / 2)];
      const rate = routeRates.get(route.id) ?? null;
      const color =
        displayLayer === "route"
          ? heatTones[heatLevel(rate)].color
          : routeColor;
      const active = selectedRoute?.id === route.id;
      const muted =
        Boolean(selectedRoute && !active) ||
        Boolean(
          selectedStop &&
          route.stopIds &&
          !route.stopIds.includes(selectedStop.id),
        );
      const width =
        displayLayer === "route" ? (active ? 9 : 7) : active ? 6 : 4;
      L.polyline(paths, {
        color: "#fff",
        weight: width + 3,
        opacity: muted || displayLayer === "stop" ? 0.28 : 0.95,
        interactive: false,
      }).addTo(layer);
      L.polyline(paths, {
        color,
        weight: width,
        opacity: muted ? 0.25 : displayLayer === "stop" ? 0.3 : 0.94,
        dashArray:
          displayLayer === "route" && rate === null ? "4 7" : undefined,
        bubblingMouseEvents: false,
        className: "route-line",
      })
        .on("click", () => onSelect("route", String(route.id)))
        .addTo(layer);
      if (!muted && displayLayer !== "stop") {
        const badge = document.createElement("span");
        badge.textContent =
          displayLayer === "route"
            ? `№${route.number} · ${percent(rate)}`
            : route.number;
        badge.style.setProperty("--route-color", color);
        L.marker(anchor, {
          icon: L.divIcon({
            className: "route-label",
            html: badge,
            iconSize: displayLayer === "route" ? [66, 22] : [22, 20],
            iconAnchor: displayLayer === "route" ? [33, 11] : [11, 10],
          }),
          interactive: false,
          keyboard: false,
          zIndexOffset: -100,
        }).addTo(layer);
      }
    }

    for (const stop of visibleStops) {
      stopMarker(
        stop,
        selectedStop?.id === stop.id,
        Boolean(selectedStop && selectedStop.id !== stop.id),
        displayLayer === "stop" ? (stopRates.get(stop.id) ?? null) : undefined,
      )
        .on("click", () => onSelect("stop", String(stop.id)))
        .addTo(layer);
    }
  }, [
    selectedRoute,
    selectedStop,
    displayLayer,
    routeRates,
    stopRates,
    onSelect,
    routes,
    visibleStops,
    drawAll,
  ]);

  useEffect(() => {
    const instance = map.current;
    if (!instance) return;
    const markers = vehicleMarkers.current;
    const seen = new Set<string>();
    for (const vehicle of vehicles) {
      seen.add(vehicle.id);
      let entry = markers.get(vehicle.id);
      if (!entry) {
        const badge = document.createElement("span");
        badge.className = "live-bus-badge";
        const marker = L.marker(vehicle.position, {
          icon: L.divIcon({
            className: "live-bus-marker",
            html: badge,
            iconSize: [56, 28],
            iconAnchor: [28, 14],
          }),
          keyboard: false,
          zIndexOffset: 500,
        }).addTo(instance);
        entry = { marker, badge };
        markers.set(vehicle.id, entry);
      }
      entry.marker.setLatLng(vehicle.position);
      entry.badge.textContent = `🚌 ${vehicle.routeNumber}`;
      entry.badge.classList.toggle("is-stale", staleVehicles);
      entry.marker
        .getElement()
        ?.setAttribute(
          "title",
          `Автобус №${vehicle.routeNumber}${staleVehicles ? " · Последняя известная позиция" : ""}`,
        );
    }
    for (const [id, { marker }] of markers) {
      if (seen.has(id)) continue;
      marker.remove();
      markers.delete(id);
    }
  }, [vehicles, staleVehicles]);

  useEffect(() => {
    const instance = map.current;
    const container = host.current;
    if (!instance || !container) return;
    if (selectedPaths && !selectedPaths.length && !stopId) return;
    const bounds = selectedPaths?.length
      ? L.latLngBounds(selectedPaths.flat())
      : overviewBounds;
    const fit = () => {
      instance.invalidateSize({ pan: false });
      if (!stopId) fitMap(instance, bounds, directory.current);
    };
    const resize = new ResizeObserver(fit);
    resize.observe(container);
    return () => resize.disconnect();
  }, [selectedPaths, showDirectory, overviewBounds, stopId]);

  useEffect(() => {
    const instance = map.current;
    if (!instance || stopLat === undefined || stopLng === undefined) return;
    const { x, y } = instance.getSize();
    const panel = activePanel && document.getElementById(`map-${activePanel}`);
    const cover = panel ? panel.getBoundingClientRect() : null;
    const target = L.point(x / 2, y / 2);
    if (cover) {
      if (cover.left > x * 0.35) target.x = cover.left / 2;
      else if (activePanel === "objects") target.y = (cover.top + 55) / 2;
      else if (cover.bottom < y - 70) target.y = (cover.bottom + y) / 2;
    }
    instance.panTo(
      instance.unproject(
        instance
          .project([stopLat, stopLng])
          .add(L.point(x / 2, y / 2).subtract(target)),
      ),
      { animate: false },
    );
  }, [activePanel, stopId, stopLat, stopLng]);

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
                onClick={() => onDirectoryMode("stop")}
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
                      {percent(stopRates.get(selectedStop.id) ?? null)} в
                      графике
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
              {visibleStops.map((stop) => {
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
      )}
    </section>
  );
}
