import { Pencil, Plus, Save, Trash2 } from "lucide-react";
import { useState } from "react";
import { replaceStops } from "./api";
import type {
  RouteGeometry,
  ScheduleStop,
  ScheduleVariant,
  ScheduleVariantDetail,
  Season,
  Station,
  StopInput,
} from "./types";
import {
  DayBadges,
  ErrorBanner,
  Modal,
  errorMessage,
  formatTime,
  isAfterMidnight,
  serviceMinute,
  timeAfter,
  timeInputValue,
} from "./ui";

interface StopDraft {
  stationId: number;
  time: string;
}

function stationLabel(station: Station, duplicateNames: Set<string>): string {
  const suffix =
    duplicateNames.has(station.name) && station.address
      ? ` · ${station.address}`
      : "";
  return `${station.name}${suffix}`;
}

function StopEditor({
  detail,
  stations,
  selectedStopId,
  onSaved,
  onClose,
  onEditVariant,
  onDeleteVariant,
}: {
  detail: ScheduleVariantDetail;
  stations: Station[];
  selectedStopId: number | "";
  onSaved: (entries: ScheduleStop[]) => void;
  onClose: () => void;
  onEditVariant: () => void;
  onDeleteVariant: () => void;
}) {
  const [entries, setEntries] = useState<StopDraft[]>(() =>
    detail.stops.map((stop) => ({
      stationId: stop.stationId,
      time: timeInputValue(stop.time),
    })),
  );
  const [busy, setBusy] = useState(false);
  const [formError, setFormError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const names = new Map<string, number>();
  for (const station of stations) {
    names.set(station.name, (names.get(station.name) ?? 0) + 1);
  }
  const duplicateNames = new Set(
    [...names.entries()].filter(([, count]) => count > 1).map(([name]) => name),
  );

  function addEntry() {
    const used = new Set(entries.map((entry) => entry.stationId));
    const station = stations.find((item) => !used.has(item.id)) ?? stations[0];
    if (!station) {
      setFormError("В справочнике нет остановок.");
      return;
    }
    const last = entries.at(-1);
    setEntries([
      ...entries,
      {
        stationId: station.id,
        time: last ? timeAfter(last.time, 5) : "06:00",
      },
    ]);
    setNotice(null);
  }

  function updateEntry(index: number, patch: Partial<StopDraft>) {
    setEntries((current) =>
      current.map((entry, itemIndex) =>
        itemIndex === index ? { ...entry, ...patch } : entry,
      ),
    );
    setNotice(null);
  }

  function removeEntry(index: number) {
    setEntries((current) =>
      current.filter((_, itemIndex) => itemIndex !== index),
    );
    setNotice(null);
  }

  async function save() {
    setFormError(null);
    setNotice(null);
    if (entries.some((entry) => !entry.stationId || !entry.time)) {
      setFormError("У каждой остановки должны быть название и время.");
      return;
    }
    const keys = new Set<string>();
    for (const entry of entries) {
      const key = `${entry.stationId}:${entry.time}`;
      if (keys.has(key)) {
        setFormError("Такая остановка и время уже добавлены.");
        return;
      }
      keys.add(key);
    }
    const ordered = [...entries].sort(
      (a, b) => serviceMinute(a.time) - serviceMinute(b.time),
    );
    for (let index = 1; index < ordered.length; index += 1) {
      if (
        serviceMinute(ordered[index].time) <=
        serviceMinute(ordered[index - 1].time)
      ) {
        setFormError(
          `Время ${ordered[index].time} должно быть позже ${ordered[index - 1].time}.`,
        );
        return;
      }
    }
    const payload: StopInput[] = ordered.map(({ stationId, time }) => ({
      stationId,
      time,
    }));
    setBusy(true);
    try {
      const saved = await replaceStops(detail.id, payload);
      const sorted = [...saved].sort(
        (a, b) => serviceMinute(a.time) - serviceMinute(b.time),
      );
      setEntries(
        sorted.map((stop) => ({
          stationId: stop.stationId,
          time: timeInputValue(stop.time),
        })),
      );
      onSaved(sorted);
      setNotice("Расписание остановок сохранено.");
    } catch (reason) {
      setFormError(errorMessage(reason));
    } finally {
      setBusy(false);
    }
  }

  return (
    <>
      {notice && (
        <div className="admin-banner success" role="status">
          {notice}
        </div>
      )}
      {formError && <ErrorBanner message={formError} />}
      <div className="admin-stop-heading">
        <div>
          <h3>Остановки рейса</h3>
          <p>{entries.length} остановок · порядок по эксплуатационному дню</p>
        </div>
        <button type="button" className="admin-button ghost" onClick={addEntry}>
          <Plus size={16} />
          Добавить остановку
        </button>
      </div>

      {entries.length === 0 ? (
        <div className="admin-empty compact">
          <strong>У рейса нет остановок</strong>
          <p>Добавьте первую остановку и сохраните расписание.</p>
        </div>
      ) : (
        <div className="admin-table-wrap">
          <table className="admin-table stop-table">
            <thead>
              <tr>
                <th scope="col">№</th>
                <th scope="col">Остановка</th>
                <th scope="col">Время</th>
                <th scope="col" aria-label="Действия" />
              </tr>
            </thead>
            <tbody>
              {entries.map((entry, index) => (
                <tr
                  key={`${entry.stationId}-${index}`}
                  className={
                    entry.stationId === Number(selectedStopId)
                      ? "selected"
                      : undefined
                  }
                >
                  <td className="muted">{index + 1}</td>
                  <td>
                    <select
                      value={entry.stationId}
                      onChange={(event) =>
                        updateEntry(index, {
                          stationId: Number(event.target.value),
                        })
                      }
                      aria-label={`Остановка ${index + 1}`}
                    >
                      {stations.map((station) => (
                        <option value={station.id} key={station.id}>
                          {stationLabel(station, duplicateNames)}
                        </option>
                      ))}
                    </select>
                  </td>
                  <td>
                    <div className="admin-time-cell">
                      <input
                        type="time"
                        value={entry.time}
                        onChange={(event) =>
                          updateEntry(index, {
                            time: event.target.value,
                          })
                        }
                        aria-label={`Время остановки ${index + 1}`}
                      />
                      {isAfterMidnight(entry.time) && (
                        <small>след. сутки</small>
                      )}
                    </div>
                  </td>
                  <td className="actions">
                    <button
                      type="button"
                      className="admin-icon-button danger"
                      aria-label="Удалить остановку"
                      onClick={() => removeEntry(index)}
                    >
                      <Trash2 size={16} />
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      <div className="admin-dialog-actions split">
        <div className="admin-action-group">
          <button
            type="button"
            className="admin-button ghost"
            onClick={onEditVariant}
          >
            <Pencil size={16} />
            Изменить рейс
          </button>
          <button
            type="button"
            className="admin-button danger"
            onClick={onDeleteVariant}
          >
            <Trash2 size={16} />
            Удалить рейс
          </button>
        </div>
        <div className="admin-action-group">
          <button
            type="button"
            className="admin-button ghost"
            onClick={onClose}
          >
            Закрыть
          </button>
          <button
            type="button"
            className="admin-button primary"
            onClick={() => void save()}
            disabled={busy}
          >
            <Save size={16} />
            {busy ? "Сохраняем…" : "Сохранить остановки"}
          </button>
        </div>
      </div>
    </>
  );
}

export function VariantDetailDialog({
  variant,
  detail,
  loading,
  error,
  stations,
  route,
  season,
  selectedStopId,
  onClose,
  onSaved,
  onEditVariant,
  onDeleteVariant,
}: {
  variant: ScheduleVariant;
  detail: ScheduleVariantDetail | null;
  loading: boolean;
  error: string | null;
  stations: Station[];
  route?: RouteGeometry;
  season?: Season;
  selectedStopId: number | "";
  onClose: () => void;
  onSaved: (entries: ScheduleStop[]) => void;
  onEditVariant: () => void;
  onDeleteVariant: () => void;
}) {
  const selectedStation = stations.find(
    (station) => station.id === Number(selectedStopId),
  );

  return (
    <Modal
      title={`Рейс ${formatTime(variant.startTime)}`}
      onClose={onClose}
      wide
    >
      <div className="admin-dialog-body">
        <div className="admin-detail-meta">
          <div>
            <span>Маршрут</span>
            <strong>{route ? `№${route.number} · ${route.name}` : "—"}</strong>
          </div>
          <div>
            <span>Сезон</span>
            <strong>{season?.name ?? "—"}</strong>
          </div>
          <div>
            <span>Дни</span>
            <strong>
              <DayBadges variant={variant} compact />
            </strong>
          </div>
          <div>
            <span>Остановка в фокусе</span>
            <strong>{selectedStation?.name ?? "не выбрана"}</strong>
          </div>
        </div>

        {error && !detail && <ErrorBanner message={error} />}
        {loading && !detail && (
          <p className="admin-loading" role="status">
            Загружаем остановки рейса…
          </p>
        )}

        {detail && (
          <StopEditor
            key={detail.id}
            detail={detail}
            stations={stations}
            selectedStopId={selectedStopId}
            onSaved={onSaved}
            onClose={onClose}
            onEditVariant={onEditVariant}
            onDeleteVariant={onDeleteVariant}
          />
        )}
      </div>
    </Modal>
  );
}
