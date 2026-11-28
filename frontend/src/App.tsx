import {
  Activity,
  ArrowRight,
  BusFront,
  CalendarDays,
  ChartNoAxesCombined,
  ChevronDown,
  Clock3,
  MapPin,
  Map as MapIcon,
  SlidersHorizontal,
  List,
  Menu,
  Route as RouteIcon,
  X,
  Gauge,
  RotateCcw,
  Target,
  type LucideIcon,
} from "lucide-react";
import {
  useCallback,
  useEffect,
  useMemo,
  useRef,
  useState,
  type ReactNode,
} from "react";
import { Diagnostics, Trend, percent } from "./Analytics";
import { CityMap, type MapLayer } from "./CityMap";
import { demoNetwork, type MapNetwork } from "./mapNetwork";
import { useTransportApi } from "./transportApi";
import { useLiveVehicles } from "./liveVehicles";
import {
  GroupChooser,
  Matrix,
  TripDetails,
  type Selection,
} from "./ServiceMatrix";
import {
  dateLabel,
  dayDate,
  dayParts,
  demoTrips,
  makeNetworkTrips,
  monthDays,
  months,
  summarize,
  tolerance,
  type Group,
  type Trip,
} from "./demo";

type Panel = "objects" | "settings" | "analytics";

const layers = [
  { id: "scheme", label: "Схема", name: "Схема маршрутов", icon: MapIcon },
  {
    id: "route",
    label: "Тепло · маршруты",
    name: "Тепловая карта по маршрутам",
    icon: BusFront,
  },
  {
    id: "stop",
    label: "Тепло · остановки",
    name: "Тепловая карта по остановкам",
    icon: MapPin,
  },
] as const;

const decimal = new Intl.NumberFormat("ru-RU", {
  maximumFractionDigits: 1,
  minimumFractionDigits: 1,
});
const integer = new Intl.NumberFormat("ru-RU");
const vehicleTime = new Intl.DateTimeFormat("ru-RU", {
  timeZone: "Asia/Yekaterinburg",
  hour: "2-digit",
  minute: "2-digit",
  second: "2-digit",
});

function Filter({
  label,
  icon: Icon,
  value,
  onChange,
  children,
}: {
  label: string;
  icon: LucideIcon;
  value: string;
  onChange: (value: string) => void;
  children: ReactNode;
}) {
  return (
    <label className="filter">
      <span>{label}</span>
      <span className="select-wrap">
        <Icon size={16} aria-hidden="true" />
        <select
          value={value}
          onChange={(event) => onChange(event.target.value)}
        >
          {children}
        </select>
        <ChevronDown className="chevron" size={14} aria-hidden="true" />
      </span>
    </label>
  );
}

function Metrics({ trips }: { trips: Trip[] }) {
  const metrics = summarize(trips);
  const cards = [
    {
      label: "В пределах графика",
      value: percent(metrics.rate),
      meta: `Допуск ±${tolerance} мин`,
      icon: Target,
      tone: "green",
    },
    {
      label: "Среднее опоздание",
      value: metrics.average === null ? "—" : decimal.format(metrics.average),
      unit: metrics.average === null ? "" : "мин",
      meta: "Среди опоздавших прибытий",
      icon: Clock3,
      tone: "orange",
    },
    {
      label: "Медиана опозданий",
      value: metrics.median === null ? "—" : decimal.format(metrics.median),
      unit: metrics.median === null ? "" : "мин",
      meta: "Среди опоздавших прибытий",
      icon: Activity,
      tone: "purple",
    },
    {
      label: "Выпавшие рейсы",
      value: metrics.missed === null ? "—" : integer.format(metrics.missed),
      meta: "Уникальные рейсы без прибытия",
      icon: BusFront,
      tone: "red",
    },
  ];

  return (
    <section className="metric-grid" aria-label="Сводные показатели">
      {cards.map(({ label, value, unit, meta, icon: Icon, tone }) => (
        <article className="panel metric" key={label}>
          <div className="metric-heading">
            <span>{label}</span>
            <span className={`metric-icon ${tone}`}>
              <Icon size={17} aria-hidden="true" />
            </span>
          </div>
          <div className="metric-value">
            {value}
            {unit && <small>{unit}</small>}
          </div>
          <p>{meta}</p>
        </article>
      ))}
    </section>
  );
}

function Ranking({
  trips,
  network,
  onSelect,
}: {
  trips: Trip[];
  network: MapNetwork;
  onSelect: (group: Group, id: number) => void;
}) {
  const [group, setGroup] = useState<Group>("route");
  const items =
    group === "route"
      ? network.routes.map(({ id, name, number }) => ({ id, name, number }))
      : network.stops.map(({ id, name, label }) => ({
          id,
          name: label ?? name,
          number: "",
        }));
  const grouped = new Map<number, Trip[]>();
  for (const trip of trips) {
    const bucket = grouped.get(trip[group]) ?? [];
    bucket.push(trip);
    grouped.set(trip[group], bucket);
  }
  const ranked = items
    .flatMap((item) => {
      const { score, rate } = summarize(grouped.get(item.id) ?? noTrips);
      return score === null ? [] : [{ ...item, score, rate }];
    })
    .sort((a, b) => a.score - b.score)
    .slice(0, 5);

  return (
    <section className="panel ranking" id="ranking">
      <div className="panel-heading">
        <div>
          <h2>Рейтинг пунктуальности</h2>
          <p>От меньшего индекса к большему</p>
        </div>
        <GroupChooser
          label="Группировка рейтинга"
          value={group}
          onChange={setGroup}
        />
      </div>
      {ranked.length ? (
        <ol className="ranking-list">
          {ranked.map((item) => (
            <li key={item.id}>
              <button
                className="rank-row"
                onClick={() => onSelect(group, item.id)}
              >
                <span className="route-number">
                  {group === "route" ? (
                    item.number
                  ) : (
                    <MapPin size={15} aria-hidden="true" />
                  )}
                </span>
                <span className="route-info">
                  <span>{item.name}</span>
                  <small>{percent(item.rate)} в графике</small>
                </span>
                <strong title="Индекс пунктуальности">
                  {item.score}
                  <span className="rank-unit"> / 100</span>
                </strong>
                <ArrowRight size={15} aria-hidden="true" />
              </button>
            </li>
          ))}
        </ol>
      ) : (
        <p className="empty-panel">Для выбранных фильтров нет данных.</p>
      )}
    </section>
  );
}

function matchesDay(month: string, day: number, dayType: string) {
  if (!dayType) return true;
  const weekday = dayDate(month, day).getUTCDay();
  const weekend = weekday === 0 || weekday === 6;
  return dayType === "weekends" ? weekend : !weekend;
}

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

const noTrips: Trip[] = [];

function TransportMap({
  demo,
  onToggleSource,
}: {
  demo: boolean;
  onToggleSource: () => void;
}) {
  const [monthId, setMonth] = useState(months[months.length - 1].id);
  const [dayType, setDayType] = useState("");
  const [routeId, setRoute] = useState("");
  const [stopId, setStop] = useState("");
  const [partId, setPart] = useState("");
  const [matrixMode, setMatrixMode] = useState<Group>("route");
  const [layer, setLayer] = useState<MapLayer>("scheme");
  const [showAll, setShowAll] = useState(false);
  const [showVehicles, setShowVehicles] = useState(false);
  const [directoryMode, setDirectoryMode] = useState<Group>("route");
  const [panel, setPanel] = useState<Panel | null>(() =>
    window.matchMedia("(min-width: 860px)").matches ? "objects" : null,
  );
  const [selection, setSelection] = useState<Selection | null>(null);
  const [menuOpen, setMenuOpen] = useState(false);
  const menuControls = useRef<HTMLDivElement>(null);
  const menuButton = useRef<HTMLButtonElement>(null);
  const days = monthDays(monthId).filter((day) =>
    matchesDay(monthId, day, dayType),
  );
  const monthLabel = dateLabel(monthId, 1, {
    month: "long",
    year: "numeric",
  }).replace(/\sг\.$/, "");
  const hourRange = dayParts.find(({ id }) => id === partId) ?? {
    start: 6,
    end: 24,
  };
  const showStatistics = layer !== "scheme" || panel === "analytics";
  const api = useTransportApi(!demo, routeId, showAll || showStatistics);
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
  const sourceData = useMemo(() => {
    if (demo) return demoTrips;
    if (!showStatistics || statsLoading) return undefined;
    return new Map(
      months.map((month, index) => [
        month.id,
        makeNetworkTrips(month, index, mapRoutes),
      ]),
    );
  }, [demo, mapRoutes, showStatistics, statsLoading]);
  const networkData = useMemo(
    () =>
      (sourceData ? months : []).map((month) => {
        const part = dayParts.find(({ id }) => id === partId);
        const eligibleDays = new Set(
          monthDays(month.id).filter((day) =>
            matchesDay(month.id, day, dayType),
          ),
        );
        const trips = (sourceData?.get(month.id) ?? []).filter(
          (trip) =>
            eligibleDays.has(trip.day) &&
            (!part ||
              (trip.plan >= part.start * 60 && trip.plan < part.end * 60)),
        );
        return { ...month, trips };
      }),
    [sourceData, dayType, partId],
  );
  const monthData = useMemo(
    () =>
      networkData.map((month) => {
        const trips = month.trips.filter(
          (trip) =>
            (!routeId || trip.route === Number(routeId)) &&
            (!stopId || trip.stop === Number(stopId)),
        );
        return { ...month, trips, rate: summarize(trips).rate };
      }),
    [networkData, routeId, stopId],
  );
  const trips = monthData.find(({ id }) => id === monthId)?.trips ?? noTrips;
  const networkTrips =
    networkData.find(({ id }) => id === monthId)?.trips ?? noTrips;
  const score = summarize(trips).score;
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
  const periodLabel = [
    monthLabel,
    dayType === "weekdays" ? "будни" : dayType === "weekends" ? "выходные" : "",
    partId ? dayParts.find(({ id }) => id === partId)?.label : "",
  ]
    .filter(Boolean)
    .join(" · ");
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

  function closeMapMenu() {
    setMenuOpen(false);
    menuButton.current?.focus();
  }

  useEffect(() => {
    if ((!panel && !menuOpen) || selection) return;
    function closeOnEscape(event: KeyboardEvent) {
      if (event.key !== "Escape" || event.defaultPrevented) return;
      if (menuOpen) closeMapMenu();
      else setPanel(null);
    }
    function closeOnOutsidePress(event: PointerEvent) {
      if (
        event.target instanceof Node &&
        !menuControls.current?.contains(event.target)
      ) {
        setMenuOpen(false);
      }
    }
    window.addEventListener("keydown", closeOnEscape);
    if (menuOpen) window.addEventListener("pointerdown", closeOnOutsidePress);
    return () => {
      window.removeEventListener("keydown", closeOnEscape);
      window.removeEventListener("pointerdown", closeOnOutsidePress);
    };
  }, [menuOpen, panel, selection]);

  function togglePanel(next: Panel) {
    if (menuOpen) closeMapMenu();
    setPanel((current) => (current === next ? null : next));
  }

  function selectLayer(next: MapLayer) {
    if (menuOpen) closeMapMenu();
    setLayer(next);
    if (next !== "scheme") setDirectoryMode(next);
    if (!demo && next === "route" && !routeId) setShowAll(true);
  }

  function toggleAllRoutes() {
    if (menuOpen) closeMapMenu();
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
    setMonth(months[months.length - 1].id);
    setDayType("");
    setRoute("");
    setStop("");
    setPart("");
  }

  return (
    <main className={`map-app${panel ? ` has-${panel}` : ""}`} id="overview">
      <CityMap
        transport={mapNetwork}
        showMetrics={Boolean(sourceData)}
        drawAll={demo || showAll}
        activePanel={panel}
        frameAll={!demo && showAll && api.pending === 0}
        vehicles={vehicles}
        staleVehicles={live.stale}
        routeId={routeId}
        stopId={stopId}
        trips={networkTrips}
        layer={layer}
        periodLabel={periodLabel}
        showDirectory={panel === "objects"}
        directoryMode={directoryMode}
        onDirectoryMode={setDirectoryMode}
        onSelect={selectMapObject}
        onClearRoute={() => selectRoute("")}
        onClearStop={() => setStop("")}
        onCloseDirectory={() => setPanel(null)}
      />
      <header className="map-hud">
        <div className="map-brand">
          <span className="map-brand-icon">
            <BusFront size={21} aria-hidden="true" />
          </span>
          <div>
            <h1>Surbus</h1>
            <p>Карта Сургута</p>
          </div>
          <div
            className="map-source-switch"
            role="group"
            aria-label="Источник данных"
          >
            <button
              type="button"
              aria-pressed={!demo}
              onClick={() => {
                if (demo) onToggleSource();
              }}
            >
              API
            </button>
            <button
              type="button"
              aria-pressed={demo}
              onClick={() => {
                if (!demo) onToggleSource();
              }}
            >
              Демо
            </button>
          </div>
        </div>
        <div className="map-hud-controls" ref={menuControls}>
          <button
            type="button"
            className="map-mobile-menu-button"
            aria-label="Меню карты"
            aria-expanded={menuOpen}
            aria-controls="map-hud-actions"
            ref={menuButton}
            onClick={() => setMenuOpen((open) => !open)}
          >
            {menuOpen ? (
              <X size={21} aria-hidden="true" />
            ) : (
              <Menu size={21} aria-hidden="true" />
            )}
          </button>
          <div
            className={`map-hud-actions${menuOpen ? " is-open" : ""}`}
            id="map-hud-actions"
          >
            <div
              className="layer-switcher"
              role="group"
              aria-label="Слой карты"
            >
              <p className="map-mobile-menu-heading" aria-hidden="true">
                Слои карты
              </p>
              {layers.map(({ id, name, label, icon: Icon }) => (
                <button
                  key={id}
                  aria-label={name}
                  aria-pressed={layer === id}
                  title={
                    !demo && id !== "scheme" ? "Тестовая статистика" : undefined
                  }
                  onClick={() => selectLayer(id)}
                >
                  <Icon size={16} aria-hidden="true" />
                  {label}
                </button>
              ))}
            </div>
            <div className="map-tools" role="group" aria-label="Панели карты">
              <p className="map-mobile-menu-heading" aria-hidden="true">
                Инструменты
              </p>
              <button
                aria-label="Фильтры"
                aria-expanded={panel === "settings"}
                aria-controls="map-settings"
                onClick={() => togglePanel("settings")}
              >
                <SlidersHorizontal size={18} aria-hidden="true" />
                <span>Фильтры</span>
              </button>
              <button
                aria-label="Маршруты и остановки"
                aria-expanded={panel === "objects"}
                aria-controls="map-objects"
                onClick={() => togglePanel("objects")}
              >
                <List size={18} aria-hidden="true" />
                <span>Объекты</span>
              </button>
              <button
                aria-label="Аналитика"
                aria-expanded={panel === "analytics"}
                aria-controls="map-analytics"
                onClick={() => togglePanel("analytics")}
              >
                <ChartNoAxesCombined size={18} aria-hidden="true" />
                <span>Аналитика</span>
              </button>
              {!demo && (
                <>
                  <button
                    aria-label="Все маршруты"
                    aria-pressed={showAll}
                    onClick={toggleAllRoutes}
                  >
                    <RouteIcon size={18} aria-hidden="true" />
                    <span>Все маршруты</span>
                  </button>
                  <button
                    aria-label="Автобусы"
                    aria-pressed={showVehicles}
                    onClick={() => {
                      if (menuOpen) closeMapMenu();
                      setShowVehicles(!showVehicles);
                    }}
                  >
                    <BusFront size={18} aria-hidden="true" />
                    <span>Автобусы</span>
                  </button>
                </>
              )}
            </div>
          </div>
        </div>
      </header>
      {!demo && <ApiStatus api={api} routeLabel={selectedRoute?.number} />}
      {!demo && showVehicles && (
        <aside
          className="vehicle-status"
          aria-label="Обновление координат автобусов"
        >
          <strong>
            {live.loading
              ? "Загружаем автобусы…"
              : live.error
                ? "Ошибка обновления автобусов"
                : !vehicles.length
                  ? "Нет координат автобусов"
                  : live.stale
                    ? `Последние известные позиции · ${vehicles.length}`
                    : `Автобусы на карте · ${vehicles.length}`}
          </strong>
          {live.freshest ? (
            <p>GPS · {vehicleTime.format(live.freshest)}</p>
          ) : null}
          {live.checkedAt ? (
            <p>Проверено · {vehicleTime.format(live.checkedAt)}</p>
          ) : null}
          {live.stale && vehicles.length > 0 && !live.error && (
            <p>API пока не передаёт свежие координаты.</p>
          )}
        </aside>
      )}
      {panel === "settings" && (
        <section
          className="floating-panel settings-panel"
          id="map-settings"
          aria-labelledby="settings-title"
        >
          <div className="floating-panel-heading">
            <h2 id="settings-title">Фильтры карты</h2>
            <button
              className="map-icon-button"
              aria-label="Закрыть фильтры"
              onClick={() => setPanel(null)}
            >
              <X size={17} />
            </button>
          </div>
          <section className="overlay-filters" aria-label="Фильтры карты">
            <Filter
              label="Месяц"
              icon={CalendarDays}
              value={monthId}
              onChange={setMonth}
            >
              {months.map((item) => (
                <option value={item.id} key={item.id}>
                  {item.label}
                </option>
              ))}
            </Filter>
            <Filter
              label="Тип дня"
              icon={Clock3}
              value={dayType}
              onChange={setDayType}
            >
              <option value="">Все дни</option>
              <option value="weekdays">Будни</option>
              <option value="weekends">Выходные</option>
            </Filter>
            <Filter
              label="Маршрут"
              icon={BusFront}
              value={routeId}
              onChange={selectRoute}
            >
              <option value="">Все маршруты</option>
              {mapRoutes.map((route) => (
                <option key={route.id} value={route.id}>
                  №{route.number} · {route.name}
                </option>
              ))}
            </Filter>
            <Filter
              label="Остановка"
              icon={MapPin}
              value={stopId}
              onChange={setStop}
            >
              <option value="">Все остановки</option>
              {availableStops.map((stop) => (
                <option key={stop.id} value={stop.id}>
                  {stop.label ?? stop.name}
                </option>
              ))}
            </Filter>
            <Filter
              label="Время суток"
              icon={Clock3}
              value={partId}
              onChange={setPart}
            >
              <option value="">Весь день</option>
              {dayParts.map((part) => (
                <option key={part.id} value={part.id}>
                  {part.label}
                </option>
              ))}
            </Filter>
            <button className="reset-button" onClick={reset}>
              <RotateCcw size={15} /> Сбросить
            </button>
          </section>
        </section>
      )}
      {panel === "analytics" && (
        <section
          className="floating-panel analytics-panel"
          id="map-analytics"
          aria-labelledby="analytics-title"
        >
          <div className="floating-panel-heading">
            <h2 id="analytics-title">Аналитика пунктуальности</h2>
            <button
              className="map-icon-button"
              aria-label="Закрыть аналитику"
              onClick={() => setPanel(null)}
            >
              <X size={17} />
            </button>
          </div>
          {statsLoading ? (
            <p className="analytics-content" role="status">
              Загружаем маршруты и остановки для расчёта статистики…
            </p>
          ) : (
            <div className="analytics-content">
              <div className="analytics-summary">
                <div>
                  <strong>{scope}</strong>
                  <p>Тестовая статистика · {periodLabel}</p>
                  {api.failed > 0 && (
                    <p>Часть маршрутов отсутствует в расчёте.</p>
                  )}
                </div>
                <a href="#diagnostics" className="analytics-score">
                  <Gauge size={17} aria-hidden="true" />
                  <span>
                    Индекс <strong>{score ?? "—"} / 100</strong>
                  </span>
                </a>
              </div>
              <Metrics trips={trips} />
              <div className="analysis-grid">
                <Trend
                  points={monthData}
                  monthId={monthId}
                  hourlyTrips={trips}
                  hourRange={hourRange}
                  onMonth={setMonth}
                />
                <Ranking
                  trips={trips}
                  network={mapNetwork}
                  onSelect={openRankedItem}
                />
              </div>
              <Matrix
                key={monthId}
                trips={trips}
                network={mapNetwork}
                month={monthId}
                days={days}
                mode={matrixMode}
                onModeChange={setMatrixMode}
                routeId={routeId}
                stopId={stopId}
                onSelect={setSelection}
              />
              <Diagnostics trips={trips} />
            </div>
          )}
        </section>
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

function ApiStatus({
  api,
  routeLabel,
}: {
  api: ReturnType<typeof useTransportApi>;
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
    !selectedDetails.data.paths.length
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
