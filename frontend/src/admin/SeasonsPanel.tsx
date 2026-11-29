import { CalendarDays, Pencil, Plus, Save, Trash2 } from "lucide-react";
import { useState } from "react";
import { createSeason, deleteSeason, updateSeason } from "./api";
import type { Season, SeasonInput } from "./types";
import {
  EmptyState,
  ErrorBanner,
  Field,
  Modal,
  errorMessage,
  formatDate,
} from "./ui";

function SeasonForm({
  mode,
  initial,
  onClose,
  onSaved,
}: {
  mode: "create" | "edit";
  initial?: Season | null;
  onClose: () => void;
  onSaved: () => void;
}) {
  const [name, setName] = useState(initial?.name ?? "");
  const [startDate, setStartDate] = useState(initial?.startDate ?? "");
  const [endDate, setEndDate] = useState(initial?.endDate ?? "");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function submit() {
    setError(null);
    if (!name.trim()) {
      setError("Укажите название сезона.");
      return;
    }
    if (!startDate || !endDate) {
      setError("Укажите начало и конец сезона.");
      return;
    }
    if (startDate > endDate) {
      setError("Начало сезона не может быть позже конца.");
      return;
    }
    const payload: SeasonInput = {
      name: name.trim(),
      startDate,
      endDate,
    };
    setBusy(true);
    try {
      if (mode === "create") await createSeason(payload);
      else await updateSeason(initial?.id ?? 0, payload);
      onSaved();
    } catch (reason) {
      setError(errorMessage(reason));
    } finally {
      setBusy(false);
    }
  }

  return (
    <Modal
      title={mode === "create" ? "Новый сезон" : "Изменить сезон"}
      onClose={onClose}
    >
      <div className="admin-dialog-body">
        {error && <ErrorBanner message={error} />}
        <div className="admin-form-grid">
          <Field label="Название">
            <input
              value={name}
              onChange={(event) => setName(event.target.value)}
              placeholder="Например, Зима 2026/27"
            />
          </Field>
          <Field label="Начало">
            <input
              type="date"
              value={startDate}
              onChange={(event) => setStartDate(event.target.value)}
            />
          </Field>
          <Field label="Конец">
            <input
              type="date"
              value={endDate}
              onChange={(event) => setEndDate(event.target.value)}
            />
          </Field>
        </div>
        <p className="admin-hint">
          При удалении сезона вместе с ним удаляются все его рейсы и остановки.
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

export function SeasonsPanel({
  seasons,
  onChanged,
}: {
  seasons: Season[];
  onChanged: () => void;
}) {
  const [form, setForm] = useState<{
    mode: "create" | "edit";
    season?: Season;
  } | null>(null);
  const [error, setError] = useState<string | null>(null);

  async function remove(season: Season) {
    if (
      !window.confirm(
        `Удалить сезон «${season.name}» вместе с рейсами и остановками?`,
      )
    ) {
      return;
    }
    setError(null);
    try {
      await deleteSeason(season.id);
      onChanged();
    } catch (reason) {
      setError(errorMessage(reason));
    }
  }

  return (
    <section className="admin-card">
      <div className="admin-card-heading">
        <div>
          <h2>Сезоны</h2>
          <p>Периоды, к которым привязаны рейсы</p>
        </div>
        <button
          type="button"
          className="admin-button primary"
          onClick={() => setForm({ mode: "create" })}
        >
          <Plus size={16} />
          Новый сезон
        </button>
      </div>

      {error && <ErrorBanner message={error} />}

      {!seasons.length ? (
        <EmptyState
          title="Сезонов пока нет"
          description="Создайте сезон вручную или загрузите xlsx с новым сезоном."
          action={
            <button
              type="button"
              className="admin-button primary"
              onClick={() => setForm({ mode: "create" })}
            >
              <Plus size={16} />
              Новый сезон
            </button>
          }
        />
      ) : (
        <div className="admin-table-wrap">
          <table className="admin-table seasons-table">
            <thead>
              <tr>
                <th scope="col">Сезон</th>
                <th scope="col">Начало</th>
                <th scope="col">Конец</th>
                <th scope="col" aria-label="Действия" />
              </tr>
            </thead>
            <tbody>
              {seasons.map((season) => (
                <tr key={season.id}>
                  <td>
                    <div className="admin-season-name">
                      <CalendarDays size={17} />
                      <strong>{season.name}</strong>
                    </div>
                  </td>
                  <td>{formatDate(season.startDate)}</td>
                  <td>{formatDate(season.endDate)}</td>
                  <td className="actions">
                    <button
                      type="button"
                      className="admin-icon-button"
                      aria-label={`Изменить сезон ${season.name}`}
                      onClick={() => setForm({ mode: "edit", season })}
                    >
                      <Pencil size={16} />
                    </button>
                    <button
                      type="button"
                      className="admin-icon-button danger"
                      aria-label={`Удалить сезон ${season.name}`}
                      onClick={() => void remove(season)}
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

      {form && (
        <SeasonForm
          mode={form.mode}
          initial={form.season}
          onClose={() => setForm(null)}
          onSaved={() => {
            setForm(null);
            onChanged();
          }}
        />
      )}
    </section>
  );
}
