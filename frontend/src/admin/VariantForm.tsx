import { Save } from "lucide-react";
import { useState } from "react";
import { createVariant, updateVariant } from "./api";
import type { RouteGeometry, ScheduleVariant, Season } from "./types";
import { ErrorBanner, Field, Modal, errorMessage, timeInputValue } from "./ui";

export function VariantForm({
  mode,
  initial,
  defaultRouteId,
  routes,
  seasons,
  onClose,
  onSaved,
}: {
  mode: "create" | "edit";
  initial?: ScheduleVariant | null;
  defaultRouteId?: number;
  routes: RouteGeometry[];
  seasons: Season[];
  onClose: () => void;
  onSaved: (variant: ScheduleVariant) => void;
}) {
  const [routeId, setRouteId] = useState(
    String(initial?.routeId ?? defaultRouteId ?? routes[0]?.id ?? ""),
  );
  const [seasonId, setSeasonId] = useState(
    String(initial?.seasonId ?? seasons[0]?.id ?? ""),
  );
  const [startTime, setStartTime] = useState(
    timeInputValue(initial?.startTime ?? "06:00"),
  );
  const [labor, setLabor] = useState(initial?.isForLaborDays ?? true);
  const [saturday, setSaturday] = useState(initial?.isForSaturdays ?? false);
  const [sunday, setSunday] = useState(initial?.isForSundaysHolydays ?? false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function submit() {
    setError(null);
    if (!routeId || !seasonId) {
      setError("Выберите маршрут и сезон.");
      return;
    }
    if (!labor && !saturday && !sunday) {
      setError("Нужно выбрать хотя бы один тип дня.");
      return;
    }
    const payload = {
      routeId: Number(routeId),
      seasonId: Number(seasonId),
      startTime,
      isForLaborDays: labor,
      isForSaturdays: saturday,
      isForSundaysHolydays: sunday,
    };
    setBusy(true);
    try {
      const saved =
        mode === "create"
          ? await createVariant(payload)
          : await updateVariant(initial?.id ?? 0, payload);
      onSaved(saved);
    } catch (reason) {
      setError(errorMessage(reason));
    } finally {
      setBusy(false);
    }
  }

  return (
    <Modal
      title={mode === "create" ? "Новый рейс" : "Изменить рейс"}
      onClose={onClose}
    >
      <div className="admin-dialog-body">
        {error && <ErrorBanner message={error} />}
        <div className="admin-form-grid">
          <Field label="Маршрут">
            <select
              value={routeId}
              onChange={(event) => setRouteId(event.target.value)}
            >
              {routes.map((route) => (
                <option value={route.id} key={route.id}>
                  №{route.number} · {route.name}
                </option>
              ))}
            </select>
          </Field>
          <Field label="Сезон">
            <select
              value={seasonId}
              onChange={(event) => setSeasonId(event.target.value)}
            >
              {seasons.map((season) => (
                <option value={season.id} key={season.id}>
                  {season.name}
                </option>
              ))}
            </select>
          </Field>
          <Field label="Отправление">
            <input
              type="time"
              value={startTime}
              onChange={(event) => setStartTime(event.target.value)}
            />
          </Field>
        </div>
        <fieldset className="admin-day-picker">
          <legend>Типы дней</legend>
          <label>
            <input
              type="checkbox"
              checked={labor}
              onChange={(event) => setLabor(event.target.checked)}
            />
            Будни
          </label>
          <label>
            <input
              type="checkbox"
              checked={saturday}
              onChange={(event) => setSaturday(event.target.checked)}
            />
            Суббота
          </label>
          <label>
            <input
              type="checkbox"
              checked={sunday}
              onChange={(event) => setSunday(event.target.checked)}
            />
            Воскресенье и праздники
          </label>
        </fieldset>
        <p className="admin-hint">
          Время хранится в эксплуатационном дне с началом в 03:00. Рейсы после
          полуночи записываются как 00:xx–02:xx.
        </p>
        <div className="admin-dialog-actions">
          <button
            type="button"
            className="admin-button ghost"
            onClick={onClose}
          >
            Отмена
          </button>
          <button
            type="button"
            className="admin-button primary"
            onClick={() => void submit()}
            disabled={busy}
          >
            <Save size={16} />
            {busy ? "Сохраняем…" : "Сохранить"}
          </button>
        </div>
      </div>
    </Modal>
  );
}
