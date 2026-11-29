import {
  BusFront,
  CalendarDays,
  Clock3,
  MapPin,
  Pencil,
  Plus,
  RefreshCw,
  Trash2,
  Upload,
} from "lucide-react";
import { useEffect, useMemo, useState } from "react";
import { FilterSelect } from "../app/FilterSelect";
import { deleteVariant as removeVariant, getVariant, getVariants } from "./api";
import type {
  DayFilter,
  RouteGeometry,
  RouteStation,
  ScheduleStop,
  ScheduleVariant,
  ScheduleVariantDetail,
  Season,
  Station,
} from "./types";
import {
  DayBadges,
  EmptyState,
  ErrorBanner,
  errorMessage,
  formatTime,
  serviceMinute,
} from "./ui";
import { VariantDetailDialog } from "./VariantDetailDialog";
import { VariantForm } from "./VariantForm";

function normalizeName(value: string): string {
  return value
    .toLocaleLowerCase("ru-RU")
    .replace(/ё/g, "е")
    .replace(/[^a-zа-я0-9]+/g, " ")
    .replace(/\s+/g, " ")
    .trim();
}

function distanceSquared(a: Station, b: RouteStation): number {
  return (a.lat - b.lat) ** 2 + (a.lng - b.lng) ** 2;
}

function routeStopsFor(
  route: RouteGeometry | undefined,
  stations: Station[],
): Station[] {
  if (!route) return [];
  const seen = new Set<number>();
  const result: Station[] = [];
  for (const subroute of route.subroutes) {
    for (const routeStation of subroute.stations) {
      const name = normalizeName(routeStation.name);
      const candidate = stations
        .filter((station) => normalizeName(station.name) === name)
        .sort(
          (left, right) =>
            distanceSquared(left, routeStation) -
            distanceSquared(right, routeStation),
        )[0];
      if (candidate && !seen.has(candidate.id)) {
        seen.add(candidate.id);
        result.push(candidate);
      }
    }
  }
  return result;
}

function stopLabel(station: Station): string {
  return station.address
    ? `${station.name} · ${station.address}`
    : station.name;
}

export function SchedulePanel({
  seasons,
  routes,
  stations,
  onImport,
}: {
  seasons: Season[];
  routes: RouteGeometry[];
  stations: Station[];
  onImport: () => void;
}) {
  const [seasonChoice, setSeasonChoice] = useState<number | "all" | null>(null);
  const [routeId, setRouteId] = useState<number | "">("");
  const [stopId, setStopId] = useState<number | "">("");
  const [dayFilter, setDayFilter] = useState<DayFilter>("");
  const [variants, setVariants] = useState<ScheduleVariant[]>([]);
  const [variantsLoading, setVariantsLoading] = useState(false);
  const [variantsError, setVariantsError] = useState<string | null>(null);
  const [selectedVariantId, setSelectedVariantId] = useState<number | null>(
    null,
  );
  const [detail, setDetail] = useState<ScheduleVariantDetail | null>(null);
  const [detailLoading, setDetailLoading] = useState(false);
  const [detailError, setDetailError] = useState<string | null>(null);
  const [form, setForm] = useState<{
    mode: "create" | "edit";
    variant?: ScheduleVariant;
  } | null>(null);
  const [localRefresh, setLocalRefresh] = useState(0);
  const [notice, setNotice] = useState<string | null>(null);

  const seasonId =
    seasonChoice === null
      ? (seasons[0]?.id ?? "")
      : seasonChoice === "all"
        ? ""
        : seasonChoice;
  const activeSeasonId =
    seasonId !== "" && !seasons.some((season) => season.id === seasonId)
      ? (seasons[0]?.id ?? "")
      : seasonId;

  const route = routes.find((item) => item.id === Number(routeId));
  const routeStops = useMemo(
    () => routeStopsFor(route, stations),
    [route, stations],
  );
  const stopOptions = routeStops.length ? routeStops : stations;
  const activeStopId = stopOptions.some(
    (station) => station.id === Number(stopId),
  )
    ? stopId
    : "";
  const selectedStop = stations.find(
    (station) => station.id === Number(activeStopId),
  );

  useEffect(() => {
    if (!routeId) return;
    const controller = new AbortController();
    void getVariants(
      Number(routeId),
      activeSeasonId === "" ? null : Number(activeSeasonId),
      dayFilter,
      controller.signal,
    )
      .then((data) => {
        if (controller.signal.aborted) return;
        setVariants(
          [...data].sort(
            (left, right) =>
              serviceMinute(left.startTime) - serviceMinute(right.startTime) ||
              left.id - right.id,
          ),
        );
      })
      .catch((error: unknown) => {
        if (!controller.signal.aborted) setVariantsError(errorMessage(error));
      })
      .finally(() => {
        if (!controller.signal.aborted) setVariantsLoading(false);
      });
    return () => controller.abort();
  }, [routeId, activeSeasonId, dayFilter, localRefresh]);

  useEffect(() => {
    if (selectedVariantId === null) return;
    const controller = new AbortController();
    void getVariant(selectedVariantId, controller.signal)
      .then((data) => {
        if (controller.signal.aborted) return;
        setDetail(data);
      })
      .catch((error: unknown) => {
        if (!controller.signal.aborted) setDetailError(errorMessage(error));
      })
      .finally(() => {
        if (!controller.signal.aborted) setDetailLoading(false);
      });
    return () => controller.abort();
  }, [selectedVariantId]);

  const selectedVariant =
    variants.find((variant) => variant.id === selectedVariantId) ?? null;

  function selectRoute(value: string) {
    setRouteId(value ? Number(value) : "");
    setStopId("");
    setSelectedVariantId(null);
    setDetail(null);
    setDetailError(null);
    setVariants([]);
    setVariantsError(null);
    setVariantsLoading(Boolean(value));
    setNotice(null);
  }

  function selectSeason(value: string) {
    setSeasonChoice(value ? Number(value) : "all");
    setVariantsError(null);
    setVariantsLoading(Boolean(routeId));
  }

  function selectDay(value: string) {
    setDayFilter(value as DayFilter);
    setVariantsError(null);
    setVariantsLoading(Boolean(routeId));
  }

  function refresh() {
    setVariantsLoading(Boolean(routeId));
    setVariantsError(null);
    setLocalRefresh((value) => value + 1);
  }

  function openVariant(variant: ScheduleVariant) {
    setDetail(null);
    setDetailError(null);
    setDetailLoading(true);
    setSelectedVariantId(variant.id);
  }

  function handleVariantSaved(saved: ScheduleVariant) {
    setVariants((current) => {
      const next = current.some((variant) => variant.id === saved.id)
        ? current.map((variant) => (variant.id === saved.id ? saved : variant))
        : [...current, saved];
      return next.sort(
        (left, right) =>
          serviceMinute(left.startTime) - serviceMinute(right.startTime) ||
          left.id - right.id,
      );
    });
    setForm(null);
    setNotice("Рейс сохранён.");
    if (selectedVariantId === saved.id) {
      setDetail((current) => (current ? { ...current, ...saved } : current));
    }
    refresh();
  }

  function handleStopSaved(entries: ScheduleStop[]) {
    if (!detail) return;
    setDetail({ ...detail, stops: entries });
    setNotice("Остановки сохранены.");
  }

  async function handleDeleteVariant(variant: ScheduleVariant) {
    if (
      !window.confirm(
        `Удалить рейс ${formatTime(variant.startTime)} и все его остановки?`,
      )
    ) {
      return;
    }
    try {
      await removeVariant(variant.id);
      setVariants((current) =>
        current.filter((item) => item.id !== variant.id),
      );
      if (selectedVariantId === variant.id) {
        setSelectedVariantId(null);
        setDetail(null);
      }
      setNotice("Рейс удалён.");
    } catch (error) {
      setVariantsError(errorMessage(error));
    }
  }

  function resetFilters() {
    setSeasonChoice(null);
    setRouteId("");
    setStopId("");
    setDayFilter("");
    setVariants([]);
    setVariantsError(null);
    setVariantsLoading(false);
    setSelectedVariantId(null);
    setDetail(null);
    setNotice(null);
  }

  const seasonName = new Map(seasons.map((season) => [season.id, season.name]));
  const selectedSeason = seasons.find(
    (season) => season.id === Number(activeSeasonId),
  );

  return (
    <div className="admin-schedule-layout">
      <aside
        className="admin-card admin-filters"
        aria-label="Фильтры расписания"
      >
        <div className="admin-card-heading">
          <div>
            <h2>Выборка</h2>
            <p>Маршрут и остановка</p>
          </div>
          <button
            type="button"
            className="admin-icon-button"
            aria-label="Сбросить фильтры"
            onClick={resetFilters}
          >
            <RefreshCw size={16} />
          </button>
        </div>
        <div className="admin-filter-fields">
          <FilterSelect
            label="Сезон"
            icon={CalendarDays}
            value={String(activeSeasonId)}
            onChange={selectSeason}
          >
            <option value="">Все сезоны</option>
            {seasons.map((season) => (
              <option value={season.id} key={season.id}>
                {season.name}
              </option>
            ))}
          </FilterSelect>
          <FilterSelect
            label="Маршрут"
            icon={BusFront}
            value={String(routeId)}
            onChange={selectRoute}
          >
            <option value="">Выберите маршрут</option>
            {routes.map((item) => (
              <option value={item.id} key={item.id}>
                №{item.number} · {item.name}
              </option>
            ))}
          </FilterSelect>
          <FilterSelect
            label="Остановка"
            icon={MapPin}
            value={String(activeStopId)}
            onChange={(value) => setStopId(value ? Number(value) : "")}
            disabled={!routeId}
          >
            <option value="">Все остановки</option>
            {stopOptions.map((station) => (
              <option value={station.id} key={station.id}>
                {stopLabel(station)}
              </option>
            ))}
          </FilterSelect>
          <FilterSelect
            label="Тип дня"
            icon={Clock3}
            value={dayFilter}
            onChange={selectDay}
          >
            <option value="">Все дни</option>
            <option value="labor">Будни</option>
            <option value="saturday">Суббота</option>
            <option value="sunday">Воскресенье и праздники</option>
          </FilterSelect>
        </div>
        <div className="admin-filter-note">
          <MapPin size={15} />
          <span>
            {selectedStop
              ? `Остановка «${selectedStop.name}» будет подсвечена в карточке рейса.`
              : "Остановка помогает найти её время в карточке выбранного рейса."}
          </span>
        </div>
      </aside>

      <section className="admin-card admin-schedule-card">
        <div className="admin-card-heading">
          <div>
            <h2>
              {route
                ? `Маршрут №${route.number} · ${route.name}`
                : "Эталонные расписания"}
            </h2>
            <p>
              {route
                ? `${selectedSeason?.name ?? "Все сезоны"} · ${variants.length} рейсов${
                    selectedStop ? ` · ${selectedStop.name}` : ""
                  }`
                : "Выберите маршрут, чтобы открыть рейсы"}
            </p>
          </div>
          <div className="admin-action-group">
            <button
              type="button"
              className="admin-button ghost"
              onClick={refresh}
              disabled={!routeId || variantsLoading}
            >
              <RefreshCw
                size={16}
                className={variantsLoading ? "spin" : undefined}
              />
              Обновить
            </button>
            <button
              type="button"
              className="admin-button primary"
              disabled={!routeId || !seasons.length}
              onClick={() => setForm({ mode: "create" })}
            >
              <Plus size={16} />
              Новый рейс
            </button>
          </div>
        </div>

        {notice && (
          <div className="admin-banner success" role="status">
            {notice}
          </div>
        )}
        {variantsError && (
          <ErrorBanner message={variantsError} onRetry={refresh} />
        )}

        {!routeId ? (
          <EmptyState
            title="Выберите маршрут"
            description="В списке слева появятся рейсы и их остановки."
          />
        ) : variantsLoading && !variants.length ? (
          <p className="admin-loading" role="status">
            Загружаем рейсы…
          </p>
        ) : !variants.length ? (
          <EmptyState
            title="Для маршрута нет рейсов"
            description="Добавьте рейс вручную или загрузите xlsx-файл."
            action={
              <div className="admin-action-group">
                <button
                  type="button"
                  className="admin-button primary"
                  onClick={() => setForm({ mode: "create" })}
                >
                  <Plus size={16} />
                  Новый рейс
                </button>
                <button
                  type="button"
                  className="admin-button ghost"
                  onClick={onImport}
                >
                  <Upload size={16} />
                  Импорт xlsx
                </button>
              </div>
            }
          />
        ) : (
          <div className="admin-table-wrap">
            <table className="admin-table schedule-table">
              <thead>
                <tr>
                  <th scope="col">Отправление</th>
                  <th scope="col">Дни</th>
                  <th scope="col">Сезон</th>
                  <th scope="col" aria-label="Действия" />
                </tr>
              </thead>
              <tbody>
                {variants.map((variant) => (
                  <tr key={variant.id}>
                    <td>
                      <strong className="admin-departure">
                        {formatTime(variant.startTime)}
                      </strong>
                    </td>
                    <td>
                      <DayBadges variant={variant} />
                    </td>
                    <td>
                      <span className="admin-muted">
                        {seasonName.get(variant.seasonId) ?? "—"}
                      </span>
                    </td>
                    <td className="actions">
                      <button
                        type="button"
                        className="admin-button compact"
                        onClick={() => openVariant(variant)}
                      >
                        Открыть
                      </button>
                      <button
                        type="button"
                        className="admin-icon-button"
                        aria-label={`Изменить рейс ${formatTime(variant.startTime)}`}
                        onClick={() => setForm({ mode: "edit", variant })}
                      >
                        <Pencil size={16} />
                      </button>
                      <button
                        type="button"
                        className="admin-icon-button danger"
                        aria-label={`Удалить рейс ${formatTime(variant.startTime)}`}
                        onClick={() => void handleDeleteVariant(variant)}
                      >
                        <Trash2 size={16} />
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>

      {form && (
        <VariantForm
          mode={form.mode}
          initial={form.variant}
          defaultRouteId={routeId ? Number(routeId) : undefined}
          routes={routes}
          seasons={seasons}
          onClose={() => setForm(null)}
          onSaved={handleVariantSaved}
        />
      )}

      {selectedVariant && (
        <VariantDetailDialog
          variant={selectedVariant}
          detail={detail}
          loading={detailLoading}
          error={detailError}
          stations={stations}
          route={route}
          season={seasons.find(
            (season) => season.id === selectedVariant.seasonId,
          )}
          selectedStopId={activeStopId}
          onClose={() => {
            setSelectedVariantId(null);
            setDetail(null);
          }}
          onSaved={handleStopSaved}
          onEditVariant={() => {
            setForm({ mode: "edit", variant: selectedVariant });
          }}
          onDeleteVariant={() => {
            void handleDeleteVariant(selectedVariant);
          }}
        />
      )}
    </div>
  );
}
