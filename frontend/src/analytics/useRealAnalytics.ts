import { useEffect, useState } from "react";
import { fetchOverview, type AnalyticsQuery, type RealResult } from "./real";

export type RealState =
  | { status: "idle" }
  | { status: "loading" }
  | { status: "ready"; result: RealResult }
  | { status: "error" };

interface Loaded {
  key: string | null;
  value: RealState;
}

const idle: RealState = { status: "idle" };

/**
 * Загрузить реальный отчёт статистики.
 *
 * Пока запрос по новым параметрам не завершён, возвращается состояние
 * загрузки: так интерфейс не показывает устаревшие показатели под новым
 * фильтром.
 */
export function useRealAnalytics(query: AnalyticsQuery | null) {
  const [state, setState] = useState<Loaded>({ key: null, value: idle });
  const key = query ? JSON.stringify(query) : null;

  useEffect(() => {
    if (!query) return;
    const controller = new AbortController();
    void fetchOverview(query, controller.signal).then(
      (result) => {
        if (!controller.signal.aborted)
          setState({ key, value: { status: "ready", result } });
      },
      () => {
        if (!controller.signal.aborted)
          setState({ key, value: { status: "error" } });
      },
    );
    return () => controller.abort();
  }, [query, key]);

  if (!key) return idle;
  return state.key === key ? state.value : ({ status: "loading" } as const);
}
