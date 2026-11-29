import { Cloud, CloudOff, RefreshCw } from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import { Brand } from "../app/Brand";
import { getRouteGeometry, getSeasons, getStations } from "./api";
import { ErrorBanner, errorMessage } from "./ui";
import { ImportPanel } from "./ImportPanel";
import { SchedulePanel } from "./SchedulePanel";
import { SeasonsPanel } from "./SeasonsPanel";
import type { RouteGeometry, Season, Station } from "./types";

type AdminTab = "schedule" | "seasons" | "import";

const tabs: { id: AdminTab; label: string }[] = [
  { id: "schedule", label: "Расписания" },
  { id: "seasons", label: "Сезоны" },
  { id: "import", label: "Импорт" },
];

export function AdminPage() {
  const [tab, setTab] = useState<AdminTab>("schedule");
  const [seasons, setSeasons] = useState<Season[]>([]);
  const [routes, setRoutes] = useState<RouteGeometry[]>([]);
  const [stations, setStations] = useState<Station[]>([]);
  const [loading, setLoading] = useState(true);
  const [errors, setErrors] = useState<string[]>([]);
  const [reloadToken, setReloadToken] = useState(0);

  useEffect(() => {
    const previous = document.title;
    document.title = "Админка · Surbus";
    return () => {
      document.title = previous;
    };
  }, []);

  const refreshAll = useCallback(() => {
    setLoading(true);
    setErrors([]);
    setReloadToken((value) => value + 1);
  }, []);

  useEffect(() => {
    const controller = new AbortController();

    void Promise.allSettled([
      getSeasons(controller.signal),
      getRouteGeometry(controller.signal),
      getStations(controller.signal),
    ]).then(([seasonsResult, routesResult, stationsResult]) => {
      if (controller.signal.aborted) return;
      const nextErrors: string[] = [];
      if (seasonsResult.status === "fulfilled") {
        setSeasons(seasonsResult.value);
      } else {
        nextErrors.push(`Сезоны: ${errorMessage(seasonsResult.reason)}`);
      }
      if (routesResult.status === "fulfilled") {
        setRoutes(routesResult.value);
      } else {
        nextErrors.push(`Маршруты: ${errorMessage(routesResult.reason)}`);
      }
      if (stationsResult.status === "fulfilled") {
        setStations(stationsResult.value);
      } else {
        nextErrors.push(`Остановки: ${errorMessage(stationsResult.reason)}`);
      }
      setErrors(nextErrors);
      setLoading(false);
    });

    return () => controller.abort();
  }, [reloadToken]);

  const reloadSeasons = useCallback(async () => {
    try {
      const next = await getSeasons();
      setSeasons(next);
    } catch (error) {
      setErrors([errorMessage(error)]);
    }
  }, []);

  const handleImported = useCallback(() => {
    void reloadSeasons();
  }, [reloadSeasons]);

  return (
    <main className="admin-page">
      <header className="admin-header">
        <Brand subtitle="Администрирование" />
        <nav className="admin-tabs" aria-label="Разделы админки">
          {tabs.map(({ id, label }) => (
            <button
              key={id}
              type="button"
              aria-pressed={tab === id}
              onClick={() => setTab(id)}
            >
              {label}
            </button>
          ))}
        </nav>
        <div className="admin-header-actions">
          <span
            className={`admin-api-status${errors.length ? " offline" : ""}`}
            title={
              errors.length
                ? "Часть данных API недоступна"
                : "Данные загружаются из API"
            }
          >
            {errors.length ? <CloudOff size={15} /> : <Cloud size={15} />}
            API
          </span>
          <button
            type="button"
            className="admin-button ghost"
            onClick={refreshAll}
            disabled={loading}
          >
            <RefreshCw size={16} className={loading ? "spin" : undefined} />
            Обновить
          </button>
          <a className="admin-back-link" href="#/">
            На карту
          </a>
        </div>
      </header>

      <div className="admin-content">
        {errors.map((message, index) => (
          <ErrorBanner
            key={`${message}-${index}`}
            message={message}
            onRetry={refreshAll}
          />
        ))}

        {loading && !seasons.length && !routes.length && !stations.length ? (
          <div className="admin-loading" role="status">
            Загружаем эталонные расписания…
          </div>
        ) : (
          <>
            {tab === "schedule" && (
              <SchedulePanel
                seasons={seasons}
                routes={routes}
                stations={stations}
                onImport={() => setTab("import")}
              />
            )}
            {tab === "seasons" && (
              <SeasonsPanel
                seasons={seasons}
                onChanged={() => void reloadSeasons()}
              />
            )}
            {tab === "import" && (
              <ImportPanel
                seasons={seasons}
                onImported={handleImported}
                onOpenSchedules={() => setTab("schedule")}
              />
            )}
          </>
        )}
      </div>
    </main>
  );
}
