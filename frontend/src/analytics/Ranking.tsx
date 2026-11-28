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

const limits = [5, 10, 20, 50] as const;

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
        return !stats || stats.score === null
          ? []
          : [{ ...item, score: stats.score, rate: stats.rate }];
      })
      .sort((a, b) => a.score - b.score)
      .slice(0, limit);
  }, [group, network, ranking, limit]);

  return (
    <section className="panel ranking" id="ranking">
      <div className="panel-heading">
        <div>
          <h2>Рейтинг пунктуальности</h2>
          <p>От меньшего индекса к большему</p>
        </div>
        <div className="ranking-controls">
          <label className="ranking-limit">
            <span>Показать</span>
            <select
              value={limit}
              onChange={(event) => setLimit(Number(event.target.value))}
              aria-label="Сколько позиций показывать"
            >
              {limits.map((value) => (
                <option key={value} value={value}>
                  {value}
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
