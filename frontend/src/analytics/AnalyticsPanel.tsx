import { Gauge, X } from "lucide-react";
import type { MapNetwork } from "../transport/model";
import { Diagnostics } from "./Diagnostics";
import { summarize } from "./metrics";
import type { Group } from "./model";
import { Ranking } from "./Ranking";
import { Matrix, type Selection } from "./ServiceMatrix";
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
  onClose: () => void;
  onMonth: (month: string) => void;
  onRankedItem: (group: Group, id: number) => void;
  onMatrixMode: (group: Group) => void;
  onSelect: (selection: Selection) => void;
}) {
  const { periodLabel, trips, monthData, days, hourRange } = analytics;
  const score = summarize(trips).score;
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
              {incomplete && <p>Часть маршрутов отсутствует в расчёте.</p>}
            </div>
            <a href="#diagnostics" className="analytics-score">
              <Gauge size={17} aria-hidden="true" />
              <span>
                Индекс <strong>{score ?? "—"} / 100</strong>
              </span>
            </a>
          </div>
          <SummaryCards trips={trips} />
          <div className="analysis-grid">
            <Trend
              points={monthData}
              monthId={monthId}
              hourlyTrips={trips}
              hourRange={hourRange}
              onMonth={onMonth}
            />
            <Ranking trips={trips} network={network} onSelect={onRankedItem} />
          </div>
          <Matrix
            key={monthId}
            trips={trips}
            network={network}
            month={monthId}
            days={days}
            mode={matrixMode}
            onModeChange={onMatrixMode}
            routeId={routeId}
            stopId={stopId}
            onSelect={onSelect}
          />
          <Diagnostics trips={trips} />
        </div>
      )}
    </section>
  );
}
