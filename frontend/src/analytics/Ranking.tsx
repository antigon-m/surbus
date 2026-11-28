import { ArrowRight, MapPin } from "lucide-react";
import { useMemo, useState } from "react";
import type { MapNetwork } from "../transport/model";
import { percent } from "./format";
import { GroupChooser } from "./GroupChooser";
import type { Group } from "./model";
import type { AnalyticsReport } from "./report";

export function Ranking({
  ranking,
  network,
  onSelect,
}: {
  ranking: AnalyticsReport["ranking"];
  network: MapNetwork;
  onSelect: (group: Group, id: number) => void;
}) {
  const [group, setGroup] = useState<Group>("route");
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
      .slice(0, 5);
  }, [group, network, ranking]);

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
