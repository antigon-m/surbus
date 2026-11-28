import { ArrowRight, Building2, MapPin } from "lucide-react";
import { useMemo, useState } from "react";
import type { MapNetwork } from "../transport/model";
import { percent } from "./format";
import type { Group } from "./model";
import type { AnalyticsReport } from "./report";

const groups = [
  ["route", "Маршруты"],
  ["stop", "Остановки"],
  ["carrier", "Перевозчики"],
] as const;
type RankingGroup = (typeof groups)[number][0];

function CarrierRows({ carriers }: { carriers: AnalyticsReport["carriers"] }) {
  return (
    <>
      {carriers.entries.length ? (
        <ol className="ranking-list">
          {carriers.entries.map(({ name, rate, routes, score }) => (
            <li key={name} className="rank-row carrier-rank-row">
              <span className="route-number">
                <Building2 size={15} aria-hidden="true" />
              </span>
              <span className="route-info">
                <span>{name}</span>
                <small>
                  {percent(rate)} в графике · Маршрутов в расчёте {routes}
                </small>
              </span>
              <strong title="Индекс пунктуальности">
                {score}
                <span className="rank-unit"> / 100</span>
              </strong>
            </li>
          ))}
        </ol>
      ) : (
        <p className="empty-panel">
          Для выбранных фильтров нет данных по перевозчикам.
        </p>
      )}
      {carriers.unassigned > 0 && (
        <p className="empty-panel">
          Исключено маршрутов без сведений о перевозчике · {carriers.unassigned}
        </p>
      )}
    </>
  );
}

export function Ranking({
  ranking,
  carriers,
  network,
  onSelect,
}: {
  ranking: AnalyticsReport["ranking"];
  carriers: AnalyticsReport["carriers"];
  network: MapNetwork;
  onSelect: (group: Group, id: number) => void;
}) {
  const [group, setGroup] = useState<RankingGroup>("route");
  const ranked = useMemo(() => {
    if (group === "carrier") return [];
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
          <p>
            {group === "carrier"
              ? "Тестовая статистика · От меньшего индекса к большему"
              : "От меньшего индекса к большему"}
          </p>
        </div>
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
      {group === "carrier" ? (
        <CarrierRows carriers={carriers} />
      ) : ranked.length ? (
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
