import { ArrowRight, MapPin } from "lucide-react";
import { useState } from "react";
import type { MapNetwork } from "../transport/model";
import { percent } from "./format";
import { GroupChooser } from "./GroupChooser";
import { summarize } from "./metrics";
import type { Group, Trip } from "./model";

export function Ranking({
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
      const { score, rate } = summarize(grouped.get(item.id) ?? []);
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
