import {
  lazy,
  Suspense,
  useCallback,
  useEffect,
  useMemo,
  useState,
} from "react";
import type { Group, TripSelection } from "../analytics/model";
import { currentMonthId, recentMonths } from "../analytics/calendar";
import { analyticsSourcePreference } from "../analytics/real";
import { usePunctuality } from "../analytics/usePunctuality";
import { defaultMonthId, months } from "../demo/months";
import { useDemoNetwork } from "../demo/useDemoNetwork";
import { createDemoFleet } from "../demo/vehicleSimulation";
import { CityMap } from "../map/CityMap";
import { routesServingStop } from "../map/routesServingStop";
import type { MapLayer, MapPanel } from "../map/types";
import { useLiveVehicles } from "../transport/useLiveVehicles";
import { useTransportNetwork } from "../transport/useTransportNetwork";
import { ApiStatus } from "./ApiStatus";
import { MapFilters } from "./MapFilters";
import { MapToolbar } from "./MapToolbar";
import { VehicleStatus } from "./VehicleStatus";

const AnalyticsPanel = lazy(() =>
  import("../analytics/AnalyticsPanel").then(({ AnalyticsPanel }) => ({
    default: AnalyticsPanel,
  })),
);
const TripDetails = lazy(() =>
  import("../analytics/TripDetails").then(({ TripDetails }) => ({
    default: TripDetails,
  })),
);
const AdminPage = lazy(() =>
  import("../admin/AdminPage").then(({ AdminPage }) => ({
    default: AdminPage,
  })),
);

function isAdminRoute(): boolean {
  const route = window.location.hash.replace(/^#\/?/, "").toLowerCase();
  return route === "admin" || route.startsWith("admin/");
}

function useAdminRoute(): boolean {
  const [admin, setAdmin] = useState(isAdminRoute);
  useEffect(() => {
    function update() {
      setAdmin(isAdminRoute());
    }
    window.addEventListener("hashchange", update);
    return () => window.removeEventListener("hashchange", update);
  }, []);
  return admin;
}

export function App() {
  const admin = useAdminRoute();
  if (admin) {
    return (
      <Suspense
        fallback={
          <main className="admin-page">
            <div className="admin-loading" role="status">
              Открываем админку…
            </div>
          </main>
        }
      >
        <AdminPage />
      </Suspense>
    );
  }
  return <MapApp />;
}

function MapApp() {
  const [demo, setDemo] = useState(false);
  return (
    <TransportMap
      key={String(demo)}
      demo={demo}
      onToggleSource={() => setDemo((current) => !current)}
    />
  );
}

function TransportMap({
  demo,
  onToggleSource,
}: {
  demo: boolean;
  onToggleSource: () => void;
}) {
  const [monthId, setMonth] = useState(() =>
    demo ? defaultMonthId : currentMonthId(),
  );
  const monthOptions = useMemo(
    () =>
      demo
        ? months.map(({ id, label }) => ({ id, label }))
        : recentMonths(6),
    [demo],
  );
  const [dayType, setDayType] = useState("");
  const [routeId, setRoute] = useState("");
  const [directionId, setDirection] = useState("");
  const [stopId, setStop] = useState("");
  const [partId, setPart] = useState("");
  const [matrixMode, setMatrixMode] = useState<Group>("route");
  const [layer, setLayer] = useState<MapLayer>("scheme");
  const [showAll, setShowAll] = useState(false);
  const [showVehicles, setShowVehicles] = useState(false);
  const [directoryMode, setDirectoryMode] = useState<Group>("route");
  const [panel, setPanel] = useState<MapPanel | null>(() =>
    window.matchMedia("(min-width: 860px)").matches ? "objects" : null,
  );
  const [selection, setSelection] = useState<TripSelection | null>(null);
  const showHeat = layer !== "scheme";
  const showStatistics = showHeat || panel === "analytics";
  const api = useTransportNetwork(
    !demo,
    routeId,
    showAll || (showStatistics && !routeId),
  );
  const live = useLiveVehicles(!demo && showVehicles);
  const demoSource = useDemoNetwork(demo);
  const mapNetwork = demo ? demoSource.network : api.network;
  const mapRoutes = mapNetwork.routes;
  const selectedRoute = mapRoutes.find((route) => route.id === Number(routeId));
  const selectedDirection = selectedRoute?.directions.find(
    ({ id }) => id === directionId,
  );
  const demoFleet = useMemo(() => {
    if (demo && showVehicles) return createDemoFleet(mapRoutes);
  }, [demo, showVehicles, mapRoutes]);
  const simulatedVehicles = useMemo(
    () =>
      selectedRoute
        ? demoFleet?.filter(
            ({ routeNumber, directionId }) =>
              routeNumber === selectedRoute.number &&
              (!selectedDirection || directionId === selectedDirection.id),
          )
        : demoFleet,
    [demoFleet, selectedRoute, selectedDirection],
  );
  const vehicles = useMemo(
    () =>
      selectedRoute
        ? live.vehicles.filter(
            ({ routeNumber, directionId }) =>
              routeNumber === selectedRoute.number &&
              (!selectedDirection || directionId === selectedDirection.id),
          )
        : live.vehicles,
    [live.vehicles, selectedRoute, selectedDirection],
  );
  const statsLoading = demo
    ? demoSource.loading
    : !api.routes ||
      !api.stations ||
      api.pending > 0 ||
      Boolean(routeId && !api.selectedDetails && !api.routes.error);
  const availableStopIds = selectedDirection?.stopIds ?? selectedRoute?.stopIds;
  const availableStops = availableStopIds
    ? mapNetwork.stops.filter((stop) => availableStopIds.includes(stop.id))
    : mapNetwork.stops;

  const analytics = usePunctuality({
    mapRoutes,
    showHeat,
    statsLoading,
    monthId,
    dayType,
    partId,
    routeId,
    stopId,
    directionId: selectedDirection?.id ?? "",
    directionLabel: selectedDirection?.label,
    source: demo ? "demo" : analyticsSourcePreference,
    enabled: showStatistics,
  });
  const selectedStop = mapNetwork.stops.find(
    (stop) => String(stop.id) === stopId,
  );
  const routesForStop = useMemo(
    () => routesServingStop(mapRoutes, selectedStop?.id),
    [mapRoutes, selectedStop],
  );
  const scope =
    [
      selectedRoute && `Маршрут №${selectedRoute.number}`,
      selectedDirection?.label,
      selectedStop && (selectedStop.label ?? selectedStop.name),
    ]
      .filter(Boolean)
      .join(" · ") || "Сургут · Все маршруты";
  const selectRoute = useCallback(
    (id: string) => {
      if (id !== routeId) setDirection("");
      const route = mapRoutes.find((item) => item.id === Number(id));
      setStop((current) =>
        route && current && !route.stopIds?.includes(Number(current))
          ? ""
          : current,
      );
      setRoute(id);
    },
    [mapRoutes, routeId],
  );

  function selectDirection(id: string) {
    const direction = selectedRoute?.directions.find((item) => item.id === id);
    if (direction && stopId && !direction.stopIds.includes(Number(stopId)))
      setStop("");
    setDirection(id);
  }

  const selectStop = useCallback(
    (id: string) => {
      const stop = id
        ? mapNetwork.stops.find((item) => String(item.id) === id)
        : undefined;
      if (
        stop &&
        selectedRoute?.stopIds &&
        !selectedRoute.stopIds.includes(stop.id)
      ) {
        setRoute("");
        setDirection("");
      }
      setStop(id);
    },
    [mapNetwork.stops, selectedRoute],
  );

  const selectMapObject = useCallback(
    (group: Group, id: string) => {
      if (group === "route") selectRoute(id);
      else selectStop(id);
      setDirectoryMode(group);
      setPanel("objects");
    },
    [selectRoute, selectStop],
  );

  const closePanel = useCallback(() => setPanel(null), []);

  function togglePanel(next: MapPanel) {
    setPanel((current) => (current === next ? null : next));
  }

  function selectLayer(next: MapLayer) {
    setLayer(next);
    if (next !== "scheme") setDirectoryMode(next);
    if (next === "route" && !routeId) setShowAll(true);
  }

  function toggleAllRoutes() {
    if (!showAll) {
      setRoute("");
      setDirection("");
      setStop("");
    }
    setShowAll(!showAll);
  }

  function openRankedItem(group: Group, id: number) {
    if (group === "route") selectRoute(String(id));
    else selectStop(String(id));
    setMatrixMode(group);
  }

  function reset() {
    setMonth(demo ? defaultMonthId : currentMonthId());
    setDayType("");
    setRoute("");
    setDirection("");
    setStop("");
    setPart("");
  }
  return (
    <main className={`map-app${panel ? ` has-${panel}` : ""}`} id="overview">
      <CityMap
        transport={mapNetwork}
        showMetrics={analytics.hasStatistics}
        drawAll={showAll}
        activePanel={panel}
        frameAll={showAll && (demo ? !demoSource.loading : api.pending === 0)}
        vehicles={vehicles}
        demoFleet={simulatedVehicles}
        staleVehicles={live.stale}
        routeId={routeId}
        selectedDirection={selectedDirection}
        onDirection={selectDirection}
        stopId={stopId}
        routeRates={analytics.routeRates}
        stopRates={analytics.stopRates}
        layer={layer}
        periodLabel={analytics.periodLabel}
        showDirectory={panel === "objects"}
        directoryMode={directoryMode}
        onDirectoryMode={setDirectoryMode}
        onSelect={selectMapObject}
        onClearRoute={() => selectRoute("")}
        onClearStop={() => setStop("")}
        onCloseDirectory={closePanel}
      />

      <MapToolbar
        demo={demo}
        onToggleSource={onToggleSource}
        layer={layer}
        onLayer={selectLayer}
        panel={panel}
        onPanel={togglePanel}
        onClosePanel={closePanel}
        dialogOpen={Boolean(selection)}
        showAll={showAll}
        onToggleAllRoutes={toggleAllRoutes}
        showVehicles={showVehicles}
        onToggleVehicles={() => setShowVehicles((current) => !current)}
      />
      {!demo && <ApiStatus api={api} routeLabel={selectedRoute?.number} />}
      {demo && (demoSource.loading || demoSource.error) && (
        <aside className="api-status" role="status">
          <strong>
            {demoSource.error
              ? "Не удалось загрузить сеть для демо"
              : "Загружаем маршруты и остановки…"}
          </strong>
          {demoSource.error && <p>{demoSource.error}</p>}
        </aside>
      )}
      {showVehicles && (
        <VehicleStatus
          live={demo ? undefined : live}
          count={simulatedVehicles?.length ?? vehicles.length}
        />
      )}
      {panel === "settings" && (
        <MapFilters
          monthId={monthId}
          monthOptions={monthOptions}
          dayType={dayType}
          partId={partId}
          routeId={routeId}
          stopId={stopId}
          routes={routesForStop}
          stops={availableStops}
          directions={selectedRoute?.directions ?? []}
          directionId={selectedDirection?.id ?? ""}
          onMonth={setMonth}
          onDayType={setDayType}
          onPart={setPart}
          onRoute={selectRoute}
          onDirection={selectDirection}
          onStop={selectStop}
          onReset={reset}
          onClose={closePanel}
        />
      )}
      {panel === "analytics" && (
        <Suspense
          fallback={
            <p className="api-status" role="status">
              Открываем аналитику…
            </p>
          }
        >
          <AnalyticsPanel
            analytics={analytics}
            scope={scope}
            statsLoading={statsLoading}
            incomplete={api.failed > 0 || Boolean(api.selectedDetails?.error)}
            network={mapNetwork}
            monthId={monthId}
            matrixMode={matrixMode}
            routeId={routeId}
            stopId={stopId}
            directionId={selectedDirection?.id ?? ""}
            onClose={closePanel}
            onMonth={setMonth}
            dayType={dayType}
            partId={partId}
            onRankedItem={openRankedItem}
            onMatrixMode={setMatrixMode}
            onSelect={setSelection}
          />
        </Suspense>
      )}
      {selection && (
        <Suspense fallback={null}>
          <TripDetails
            network={mapNetwork}
            selection={selection}
            onClose={() => setSelection(null)}
          />
        </Suspense>
      )}
    </main>
  );
}
