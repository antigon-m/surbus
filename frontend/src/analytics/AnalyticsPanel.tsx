import "./analytics.css";
import { Download, Gauge, X } from "lucide-react";
import { useMemo, useRef } from "react";
import type { MapNetwork } from "../transport/model";
import { Carriers } from "./Carriers";
import { Diagnostics } from "./Diagnostics";
import { months } from "../demo/months";
import { makeNetworkTrips } from "../demo/trips";
import { planLabel } from "./format";
import { tripFilter } from "./period";
import { exportHref, fetchTrips } from "./real";
import { useAnalyticsReport } from "./useAnalyticsReport";
import type { Group, TripSelection } from "./model";
import { Ranking } from "./Ranking";
import { Realtime } from "./Realtime";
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
  focusDay,
  matrixMode,
  routeId,
  stopId,
  directionId,
  deviceCode,
  dayType,
  partId,
  onClose,
  onMonth,
  onRankedItem,
  onMatrixMode,
  onSelect,
  onClearVehicle,
}: {
  analytics: PunctualityData;
  statsLoading: boolean;
  incomplete: boolean;
  scope: string;
  network: MapNetwork;
  monthId: string;
  focusDay: number;
  matrixMode: Group;
  routeId: string;
  stopId: string;
  directionId: string;
  deviceCode: string;
  dayType: string;
  partId: string;
  onClose: () => void;
  onMonth: (month: string) => void;
  onRankedItem: (group: Group, id: number) => void;
  onMatrixMode: (group: Group) => void;
  onSelect: (selection: TripSelection) => void;
  onClearVehicle: () => void;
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
              subrouteId: directionId,
              day,
              group,
              id,
            })
        : undefined,
    [realReport, monthId, dayType, partId, routeId, stopId, directionId],
  );
  const exportQuery = useMemo(
    () => ({
      month: monthId,
      dayType,
      partId,
      routeId,
      stopId,
      subrouteId: directionId,
    }),
    [monthId, dayType, partId, routeId, stopId, directionId],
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

  const realtime = demoEnabled ? null : (
    <Realtime
      key={`${routeId}-${deviceCode}`}
      routeId={routeId}
      network={network}
      deviceCode={deviceCode}
      onClearDevice={onClearVehicle}
    />
  );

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
        <div className="analytics-content">
          <p className="empty-panel" role="status">
            {statsLoading
              ? "Загружаем маршруты и остановки для расчёта статистики…"
              : analytics.realLoading
                ? "Загружаем статистику портала…"
                : analytics.realError
                  ? "Не удалось получить статистику с сервера. Проверьте соединение и повторите попытку."
                  : demoEnabled
                    ? result?.error
                      ? "Не удалось рассчитать демо-статистику."
                      : "Рассчитываем демо-статистику…"
                    : analytics.realPositions > 0
                      ? `Накоплено GPS-меток: ${analytics.realPositions}, прибытий: ${analytics.realVisits}. Для расчёта интервалов нужно минимум два прибытия на пару «маршрут — остановка» — история ещё копится.`
                      : "За период нет накопленных GPS-наблюдений."}
          </p>
          {realtime}
        </div>
      ) : (
        <div className="analytics-content">
          <div className="analytics-toolbar">
            <div className="analytics-toolbar-text">
              <strong>Выгрузка отчёта</strong>
              <span>CSV или XLSX с текущими фильтрами</span>
            </div>
            <div className="analytics-export">
              {realReport ? (
                <>
                  <a
                    className="analytics-export-link"
                    href={exportHref("csv", exportQuery)}
                    download
                  >
                    <Download size={15} aria-hidden="true" /> Скачать CSV
                  </a>
                  <a
                    className="analytics-export-link"
                    href={exportHref("xlsx", exportQuery)}
                    download
                  >
                    <Download size={15} aria-hidden="true" /> Скачать XLSX
                  </a>
                </>
              ) : (
                <>
                  <button
                    className="analytics-export-link"
                    type="button"
                    disabled
                    title="Выгрузка доступна, когда панель показывает реальные данные портала"
                  >
                    <Download size={15} aria-hidden="true" /> CSV
                  </button>
                  <button
                    className="analytics-export-link"
                    type="button"
                    disabled
                    title="Выгрузка доступна, когда панель показывает реальные данные портала"
                  >
                    <Download size={15} aria-hidden="true" /> XLSX
                  </button>
                </>
              )}
            </div>
          </div>
          <div className="analytics-summary">
            <div>
              <strong>{scope}</strong>
              <p>
                {realReport ? "Данные портала (GPS)" : "Демо-статистика"} ·{" "}
                {periodLabel}
              </p>
              <div className="analytics-badges">
                <span
                  className={`analytics-badge ${realReport ? "real" : "demo"}`}
                >
                  {realReport ? "Реальные данные (GPS)" : "Демо-данные"}
                </span>
                <span
                  className={`analytics-badge ${report.planSources.includes("schedule") ? "plan" : "median"}`}
                  title={`Источник нормы: ${planLabel(report.planSources)}`}
                >
                  {report.planSources.includes("schedule")
                    ? "План = расписание"
                    : "План = медиана фактических интервалов"}
                </span>
              </div>
              {analytics.truncated && (
                <p>Расчёт ограничен лимитом наблюдений; данные неполные.</p>
              )}
              {incomplete && <p>Часть маршрутов отсутствует в расчёте.</p>}
              <p className="analytics-date-note">
                Карта и матрица — за{" "}
                {analytics.selectedDateLabel.replace(/\sг\.$/, "")}. Сводка и
                рейтинги — за месяц.
              </p>
            </div>
            <div className="analytics-summary-side">
              <a href="#diagnostics" className="analytics-score">
                <Gauge size={17} aria-hidden="true" />
                <span>
                  Индекс <strong>{report.summary.score ?? "—"} / 100</strong>
                </span>
              </a>
            </div>
          </div>
          <SummaryCards metrics={report.summary} />
          {realtime}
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
            key={`${monthId}-${focusDay}`}
            containerRef={matrix}
            report={report}
            getTrips={getTrips}
            loadTrips={loadTrips}
            network={network}
            month={monthId}
            days={days}
            focusDay={focusDay}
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
