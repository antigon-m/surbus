import { percent } from "./format";
import type { ReportCarriers } from "./report";
import "./carriers.css";

const decimal = new Intl.NumberFormat("ru-RU", { maximumFractionDigits: 1 });

export function Carriers({ carriers }: { carriers: ReportCarriers }) {
  const entries = carriers.entries;

  return (
    <section
      className="carriers"
      id="carriers"
      aria-labelledby="carriers-title"
    >
      <div className="carrier-heading">
        <div>
          <h2 id="carriers-title">Перевозчики с опозданиями</h2>
          <p>Компании, чьи автобусы чаще отстают от графика</p>
        </div>
      </div>
      {entries.length ? (
        <div className="carrier-grid">
          {entries.map((entry, index) => (
            <article className="panel carrier-card" key={entry.name}>
              <header className="carrier-card-head">
                <span className="carrier-rank">{index + 1}</span>
                <div className="carrier-name">
                  <h3>{entry.short ?? entry.name}</h3>
                  {entry.short && entry.short !== entry.name && (
                    <p>{entry.name}</p>
                  )}
                </div>
                <strong className="carrier-share" title="Доля опозданий">
                  {percent(entry.lateShare)}
                </strong>
              </header>
              <dl className="carrier-metrics">
                <div>
                  <dt>Опозданий</dt>
                  <dd>
                    {entry.late} из {entry.count}
                  </dd>
                </div>
                <div>
                  <dt>Среднее отклонение</dt>
                  <dd>
                    {entry.averageDelay === null
                      ? "—"
                      : `${decimal.format(entry.averageDelay)} мин`}
                  </dd>
                </div>
                <div>
                  <dt>Маршрутов</dt>
                  <dd>{entry.routes}</dd>
                </div>
              </dl>
              {entry.routeNumbers.length > 0 && (
                <p className="carrier-routes" aria-label="Маршруты">
                  {entry.routeNumbers.map((number) => (
                    <span key={number}>{number}</span>
                  ))}
                </p>
              )}
              {(entry.director ||
                entry.address ||
                entry.phone ||
                entry.email) && (
                <dl className="carrier-contacts">
                  {entry.director && (
                    <div>
                      <dt>Руководитель</dt>
                      <dd>{entry.director}</dd>
                    </div>
                  )}
                  {entry.address && (
                    <div>
                      <dt>Адрес</dt>
                      <dd>{entry.address}</dd>
                    </div>
                  )}
                  {entry.phone && (
                    <div>
                      <dt>Телефон</dt>
                      <dd>{entry.phone}</dd>
                    </div>
                  )}
                  {entry.email && (
                    <div>
                      <dt>E-mail</dt>
                      <dd>
                        <a href={`mailto:${entry.email}`}>{entry.email}</a>
                      </dd>
                    </div>
                  )}
                </dl>
              )}
            </article>
          ))}
        </div>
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
    </section>
  );
}
