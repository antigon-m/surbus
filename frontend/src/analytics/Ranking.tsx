import { ArrowRight, MapPin } from "lucide-react";
import { useMemo, useState } from "react";
import type { MapNetwork } from "../transport/model";
import { percent } from "./format";
import type { Group } from "./model";
import type { AnalyticsReport } from "./report";

const groups = [
  ["route", "Маршруты"],
  ["stop", "Остановки"],
] as const;
type RankingGroup = (typeof groups)[number][0];

const sorts = [
  ["score", "Индекс"],
  ["deviation", "|Отклонение|"],
] as const;
type SortMode = (typeof sorts)[number][0];

const decimal = new Intl.NumberFormat("ru-RU", { maximumFractionDigits: 1 });

function deviationLabel(value: number | null) {
  if (value === null) return "—";
  return `${value > 0 ? "+" : ""}${decimal.format(value)} мин`;
}

/** Модуль среднего отклонения: строки без данных уходят в конец. */
function deviationKey(value: number | null) {
  return value === null ? -1 : Math.abs(value);
}

export function Ranking({
  ranking,
  network,
  onSelect,
}: {
  ranking: AnalyticsReport["ranking"];
  network: MapNetwork;
  onSelect: (group: Group, id: number) => void;
}) {
  const [group, setGroup] = useState<RankingGroup>("route");
  const [limit, setLimit] = useState<number>(10);
  const [sortBy, setSortBy] = useState<SortMode>("score");
  const ranked = useMemo(() => {
    const items =
      group === "route"
        ? network.routes.map(({ id, name, number }) => ({ id, name, number }))
        : network.stops.map(({ id, name, label }) => ({
            id,
            name: label ?? name,
            number: "",
          }));
    return items
      .flatMap((item) => {
        const stats = ranking[group].get(item.id);
        if (!stats) return [];
        if (sortBy === "score" && stats.score === null) return [];
        return [
          {
            ...item,
            score: stats.score,
            rate: stats.rate,
            average: stats.average ?? null,
          },
        ];
      })
      .sort((a, b) =>
        sortBy === "deviation"
          ? deviationKey(b.average) - deviationKey(a.average) ||
            (a.score ?? 101) - (b.score ?? 101)
          : (a.score ?? 101) - (b.score ?? 101),
      )
      .slice(0, limit);
  }, [group, network, ranking, limit, sortBy]);

  return (
    <section className="panel ranking" id="ranking">
      <div className="panel-heading">
        <div>
          <h2>Рейтинг пунктуальности</h2>
          <p>
            {sortBy === "score"
              ? "От меньшего индекса к большему"
              : "От большего отклонения к меньшему"}
          </p>
        </div>
        <div className="ranking-controls">
          <label className="ranking-limit">
            <span>Топ</span>
            <input
              type="number"
              min={1}
              max={100}
              value={limit}
              onChange={(event) =>
                setLimit(
                  Math.min(100, Math.max(1, Number(event.target.value) || 1)),
                )
              }
              aria-label="Сколько позиций показывать"
            />
          </label>
          <label className="ranking-limit">
            <span>Сортировка</span>
            <select
              value={sortBy}
              onChange={(event) => setSortBy(event.target.value as SortMode)}
              aria-label="Порядок рейтинга"
            >
              {sorts.map(([id, label]) => (
                <option key={id} value={id}>
                  {label}
                </option>
              ))}
            </select>
          </label>
          <div
            className="segmented"
            role="group"
            aria-label="Группировка рейтинга"
          >
            {groups.map(([id, label]) => (
              <button
                key={id}
                aria-pressed={group === id}
                onClick={() => setGroup(id)}
              >
                {label}
              </button>
            ))}
          </div>
        </div>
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
                {sortBy === "deviation" ? (
                  <strong
                    className="rank-deviation"
                    title="Среднее отклонение от плана"
                  >
                    {deviationLabel(item.average)}
                  </strong>
                ) : (
                  <strong title="Индекс пунктуальности">
                    {item.score}
                    <span className="rank-unit"> / 100</span>
                  </strong>
                )}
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
