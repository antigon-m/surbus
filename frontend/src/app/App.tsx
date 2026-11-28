import { useCallback, useState } from "react";
import { AnalyticsPanel } from "../analytics/AnalyticsPanel";
import type { Group } from "../analytics/model";
import type { Selection } from "../analytics/ServiceMatrix";
import { TripDetails } from "../analytics/TripDetails";
import { usePunctuality } from "../analytics/usePunctuality";
import { defaultMonthId } from "../demo/months";
import { demoNetwork } from "../demo/network";
import { CityMap } from "../map/CityMap";
import type { MapLayer, MapPanel } from "../map/types";
import { useLiveVehicles } from "../transport/useLiveVehicles";
import { useTransportNetwork } from "../transport/useTransportNetwork";
import { ApiStatus } from "./ApiStatus";
import { MapFilters } from "./MapFilters";
import { MapToolbar } from "./MapToolbar";
import { VehicleStatus } from "./VehicleStatus";

export function App() {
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
  const [monthId, setMonth] = useState(defaultMonthId);
  const [dayType, setDayType] = useState("");
  const [routeId, setRoute] = useState("");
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
  const [selection, setSelection] = useState<Selection | null>(null);
  const showStatistics = layer !== "scheme" || panel === "analytics";
  const api = useTransportNetwork(!demo, routeId, showAll || showStatistics);
  const live = useLiveVehicles(!demo && showVehicles);
  const mapNetwork = demo ? demoNetwork : api.network;
  const mapRoutes = mapNetwork.routes;
  const selectedRoute = mapRoutes.find((route) => route.id === Number(routeId));
  const vehicles = selectedRoute
    ? live.vehicles.filter(
        ({ routeNumber }) => routeNumber === selectedRoute.number,
      )
    : live.vehicles;
  const statsLoading =
    !demo && (!api.routes || !api.stations || api.pending > 0);
  const availableStops = selectedRoute?.stopIds
    ? mapNetwork.stops.filter((stop) =>
        selectedRoute.stopIds?.includes(stop.id),
      )
    : mapNetwork.stops;

  const analytics = usePunctuality({
    demo,
    mapRoutes,
    showStatistics,
    statsLoading,
    monthId,
    dayType,
    partId,
    routeId,
    stopId,
  });
  const selectedStop = mapNetwork.stops.find(
    (stop) => String(stop.id) === stopId,
  );
  const scope =
    [
      selectedRoute && `Маршрут №${selectedRoute.number}`,
      selectedStop && (selectedStop.label ?? selectedStop.name),
    ]
      .filter(Boolean)
      .join(" · ") || "Сургут · Все маршруты";
  const selectRoute = useCallback(
    (id: string) => {
      const route = mapRoutes.find((item) => item.id === Number(id));
      setStop((current) =>
        route && current && !route.stopIds?.includes(Number(current))
          ? ""
          : current,
      );
      setRoute(id);
    },
    [mapRoutes],
  );

  const selectMapObject = useCallback(
    (group: Group, id: string) => {
      if (group === "route") selectRoute(id);
      else setStop(id);
      setDirectoryMode(group);
      setPanel("objects");
    },
    [selectRoute],
  );

  const closePanel = useCallback(() => setPanel(null), []);

  function togglePanel(next: MapPanel) {
    setPanel((current) => (current === next ? null : next));
  }

  function selectLayer(next: MapLayer) {
    setLayer(next);
    if (next !== "scheme") setDirectoryMode(next);
    if (!demo && next === "route" && !routeId) setShowAll(true);
  }

  function toggleAllRoutes() {
    if (!showAll) {
      setRoute("");
      setStop("");
    }
    setShowAll(!showAll);
  }

  function openRankedItem(group: Group, id: number) {
    if (group === "route") selectRoute(String(id));
    else setStop(String(id));
    setMatrixMode(group);
    document.getElementById("matrix")?.scrollIntoView({ block: "start" });
  }

  function reset() {
    setMonth(defaultMonthId);
    setDayType("");
    setRoute("");
    setStop("");
    setPart("");
  }
  return (
    <main className={`map-app${panel ? ` has-${panel}` : ""}`} id="overview">
      <CityMap
        transport={mapNetwork}
        showMetrics={analytics.hasStatistics}
        drawAll={demo || showAll}
        activePanel={panel}
        frameAll={!demo && showAll && api.pending === 0}
        vehicles={vehicles}
        staleVehicles={live.stale}
        routeId={routeId}
        stopId={stopId}
        trips={analytics.networkTrips}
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
      {!demo && showVehicles && (
        <VehicleStatus live={live} count={vehicles.length} />
      )}
      {panel === "settings" && (
        <MapFilters
          monthId={monthId}
          dayType={dayType}
          partId={partId}
          routeId={routeId}
          stopId={stopId}
          routes={mapRoutes}
          stops={availableStops}
          onMonth={setMonth}
          onDayType={setDayType}
          onPart={setPart}
          onRoute={selectRoute}
          onStop={setStop}
          onReset={reset}
          onClose={closePanel}
        />
      )}
      {panel === "analytics" && (
        <AnalyticsPanel
          analytics={analytics}
          scope={scope}
          statsLoading={statsLoading}
          incomplete={api.failed > 0}
          network={mapNetwork}
          monthId={monthId}
          matrixMode={matrixMode}
          routeId={routeId}
          stopId={stopId}
          onClose={closePanel}
          onMonth={setMonth}
          onRankedItem={openRankedItem}
          onMatrixMode={setMatrixMode}
          onSelect={setSelection}
        />
      )}
      {selection && (
        <TripDetails
          network={mapNetwork}
          selection={selection}
          onClose={() => setSelection(null)}
        />
      )}
    </main>
  );
}
