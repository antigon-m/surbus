import "./analytics.css";
import { Gauge, X } from "lucide-react";
import { useMemo, useRef } from "react";
import type { MapNetwork } from "../transport/model";
import { Carriers } from "./Carriers";
import { Diagnostics } from "./Diagnostics";
import { months } from "../demo/months";
import { makeNetworkTrips } from "../demo/trips";
import { tripFilter } from "./period";
import { fetchTrips } from "./real";
import { useAnalyticsReport } from "./useAnalyticsReport";
import type { Group, TripSelection } from "./model";
import { Ranking } from "./Ranking";
import { Matrix } from "./ServiceMatrix";
import { SummaryCards } from "./SummaryCards";
import { Trend } from "./Trend";
import type { PunctualityData } from "./usePunctuality";

export function AnalyticsPanel({
  analytics,
  statsLoading,
  incomplete,
  scope,
  network,
  monthId,
  matrixMode,
  routeId,
  stopId,
  dayType,
  partId,
  onClose,
  onMonth,
  onRankedItem,
  onMatrixMode,
  onSelect,
}: {
  analytics: PunctualityData;
  statsLoading: boolean;
  incomplete: boolean;
  scope: string;
  network: MapNetwork;
  monthId: string;
  matrixMode: Group;
  routeId: string;
  stopId: string;
  dayType: string;
  partId: string;
  onClose: () => void;
  onMonth: (month: string) => void;
  onRankedItem: (group: Group, id: number) => void;
  onMatrixMode: (group: Group) => void;
  onSelect: (selection: TripSelection) => void;
}) {
  const matrix = useRef<HTMLElement>(null);
  const { periodLabel, days, hourRange, realReport, demoEnabled } = analytics;
  const input = useMemo(
    () =>
      statsLoading || realReport || !demoEnabled
        ? null
        : {
            routes: network.routes.map(({ id, stopIds, carrier, number }) => ({
              id,
              stopIds,
              carrier,
              number,
            })),
            monthId,
            dayType,
            partId,
            routeId,
            stopId,
          },
    [
      statsLoading,
      realReport,
      demoEnabled,
      network.routes,
      monthId,
      dayType,
      partId,
      routeId,
      stopId,
    ],
  );
  const result = useAnalyticsReport(input);
  const report = realReport ?? result?.report;
  const loadTrips = useMemo(
    () =>
      realReport
        ? (group: Group, id: number, day: number) =>
            fetchTrips({
              month: monthId,
              dayType,
              partId,
              routeId,
              stopId,
              day,
              group,
              id,
            })
        : undefined,
    [realReport, monthId, dayType, partId, routeId, stopId],
  );

  function getTrips(group: Group, id: number, day: number) {
    if (!input) return [];
    const index = months.findIndex((month) => month.id === monthId);
    if (index < 0) return [];
    const filter = tripFilter(monthId, input, routeId, stopId);
    return makeNetworkTrips(months[index], index, input.routes, {
      ...filter,
      [group]: id,
      days: new Set([day]),
    });
  }

  function selectRankedItem(group: Group, id: number) {
    onRankedItem(group, id);
    matrix.current?.scrollIntoView({ block: "start" });
  }

  return (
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
          onClick={onClose}
        >
          <X size={17} />
        </button>
      </div>
      {!report ? (
        <p className="analytics-content" role="status">
          {statsLoading
            ? "Загружаем маршруты и остановки для расчёта статистики…"
            : analytics.realLoading
              ? "Загружаем статистику портала…"
              : !demoEnabled
                ? "За период нет накопленных GPS-наблюдений."
                : result?.error
                  ? "Не удалось рассчитать статистику."
                  : "Рассчитываем статистику…"}
        </p>
      ) : (
        <div className="analytics-content">
          <div className="analytics-summary">
            <div>
              <strong>{scope}</strong>
              <p>
                {realReport ? "Данные портала (GPS)" : "Демо-статистика"} ·{" "}
                {periodLabel}
              </p>
              {analytics.fallback && (
                <p>Реальных наблюдений пока нет — показана демо-статистика.</p>
              )}
              {analytics.truncated && (
                <p>Расчёт ограничен лимитом наблюдений; данные неполные.</p>
              )}
              {incomplete && <p>Часть маршрутов отсутствует в расчёте.</p>}
            </div>
            <a href="#diagnostics" className="analytics-score">
              <Gauge size={17} aria-hidden="true" />
              <span>
                Индекс <strong>{report.summary.score ?? "—"} / 100</strong>
              </span>
            </a>
          </div>
          <SummaryCards metrics={report.summary} />
          <div className="analysis-grid">
            <Trend
              points={report.points}
              monthId={monthId}
              hours={report.hours}
              hourRange={hourRange}
              weatherAvailable={analytics.weatherAvailable}
              onMonth={onMonth}
            />
            <Ranking
              ranking={report.ranking}
              network={network}
              onSelect={selectRankedItem}
            />
          </div>
          <Carriers carriers={report.carriers} />
          <Matrix
            key={monthId}
            containerRef={matrix}
            report={report}
            getTrips={getTrips}
            loadTrips={loadTrips}
            network={network}
            month={monthId}
            days={days}
            mode={matrixMode}
            onModeChange={onMatrixMode}
            routeId={routeId}
            stopId={stopId}
            onSelect={onSelect}
          />
          <Diagnostics
            metrics={report.summary}
            intervals={report.intervals}
            defects={report.defects}
            planSources={report.planSources}
          />
        </div>
      )}
    </section>
  );
}
