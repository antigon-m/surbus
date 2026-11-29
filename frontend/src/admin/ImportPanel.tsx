import {
  AlertTriangle,
  CheckCircle2,
  FileSpreadsheet,
  Info,
  Trash2,
  UploadCloud,
} from "lucide-react";
import { useRef, useState } from "react";
import { importSchedules } from "./api";
import type { ImportReport, Season } from "./types";
import { ErrorBanner, Field, errorMessage } from "./ui";

function formatSize(bytes: number): string {
  if (bytes < 1024) return `${bytes} Б`;
  if (bytes < 1024 * 1024) return `${Math.round(bytes / 1024)} КБ`;
  return `${(bytes / 1024 / 1024).toFixed(1)} МБ`;
}

function reportStatus(report: ImportReport): "success" | "warning" | "error" {
  if (report.errors.length) return "error";
  if (report.warnings.length) return "warning";
  return "success";
}

function reportTitle(report: ImportReport): string {
  if (report.errors.length) return "Есть ошибки";
  if (report.warnings.length) return "Импортировано с предупреждениями";
  return "Импортировано";
}

export function ImportPanel({
  seasons,
  onImported,
  onOpenSchedules,
}: {
  seasons: Season[];
  onImported: () => void;
  onOpenSchedules: () => void;
}) {
  const input = useRef<HTMLInputElement>(null);
  const [files, setFiles] = useState<File[]>([]);
  const [season, setSeason] = useState("");
  const [seasonStart, setSeasonStart] = useState("");
  const [seasonEnd, setSeasonEnd] = useState("");
  const [route, setRoute] = useState("");
  const [labor, setLabor] = useState(true);
  const [saturday, setSaturday] = useState(false);
  const [sunday, setSunday] = useState(false);
  const [dryRun, setDryRun] = useState(false);
  const [strict, setStrict] = useState(false);
  const [stationMap, setStationMap] = useState("");
  const [dragging, setDragging] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [reports, setReports] = useState<ImportReport[] | null>(null);

  function addFiles(selected: FileList | File[]) {
    const accepted = Array.from(selected).filter((file) =>
      file.name.toLocaleLowerCase("ru-RU").endsWith(".xlsx"),
    );
    if (accepted.length !== Array.from(selected).length) {
      setError("Можно загружать только файлы .xlsx.");
    } else {
      setError(null);
    }
    setFiles((current) => {
      const keys = new Set(current.map((file) => `${file.name}:${file.size}`));
      return [
        ...current,
        ...accepted.filter((file) => !keys.has(`${file.name}:${file.size}`)),
      ];
    });
    setReports(null);
  }

  function removeFile(index: number) {
    setFiles((current) => current.filter((_, item) => item !== index));
    setReports(null);
  }

  async function submit() {
    setError(null);
    setReports(null);
    if (!files.length) {
      setError("Добавьте хотя бы один xlsx-файл.");
      return;
    }
    if (!labor && !saturday && !sunday) {
      setError("Выберите хотя бы один тип дня.");
      return;
    }
    if (Boolean(seasonStart) !== Boolean(seasonEnd)) {
      setError("Для нового сезона нужны обе даты.");
      return;
    }
    if (seasonStart && seasonStart > seasonEnd) {
      setError("Начало сезона не может быть позже конца.");
      return;
    }
    if (stationMap.trim()) {
      try {
        const parsed: unknown = JSON.parse(stationMap);
        if (!parsed || typeof parsed !== "object" || Array.isArray(parsed)) {
          throw new Error("Ожидается JSON-объект");
        }
        for (const value of Object.values(parsed)) {
          if (typeof value !== "number" || !Number.isInteger(value)) {
            throw new Error("Идентификаторы должны быть целыми числами");
          }
        }
      } catch (reason) {
        setError(`Карта остановок: ${errorMessage(reason)}`);
        return;
      }
    }

    const form = new FormData();
    for (const file of files) form.append("files", file);
    if (season.trim()) form.append("season", season.trim());
    if (seasonStart) form.append("season_start", seasonStart);
    if (seasonEnd) form.append("season_end", seasonEnd);
    if (route.trim()) form.append("route", route.trim());
    const days = [
      labor ? "labor" : "",
      saturday ? "saturday" : "",
      sunday ? "sunday" : "",
    ]
      .filter(Boolean)
      .join(",");
    form.append("days", days);
    form.append("dry_run", String(dryRun));
    form.append("strict", String(strict));
    if (stationMap.trim()) form.append("station_map", stationMap);

    setBusy(true);
    try {
      const result = await importSchedules(form);
      setReports(result);
      if (!dryRun && result.some((report) => !report.errors.length)) {
        onImported();
      }
    } catch (reason) {
      setError(errorMessage(reason));
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="admin-import-layout">
      <section className="admin-card">
        <div className="admin-card-heading">
          <div>
            <h2>Импорт xlsx</h2>
            <p>Добавляются только недостающие рейсы и времена остановок</p>
          </div>
        </div>

        {error && <ErrorBanner message={error} />}

        <div
          className={`admin-dropzone${dragging ? " dragging" : ""}`}
          role="button"
          tabIndex={0}
          onClick={() => input.current?.click()}
          onKeyDown={(event) => {
            if (event.key === "Enter" || event.key === " ") {
              event.preventDefault();
              input.current?.click();
            }
          }}
          onDragOver={(event) => {
            event.preventDefault();
            setDragging(true);
          }}
          onDragLeave={() => setDragging(false)}
          onDrop={(event) => {
            event.preventDefault();
            setDragging(false);
            addFiles(event.dataTransfer.files);
          }}
        >
          <UploadCloud size={30} aria-hidden="true" />
          <strong>Перетащите сюда xlsx-файлы</strong>
          <p>или нажмите, чтобы выбрать на диске</p>
          <input
            ref={input}
            type="file"
            accept=".xlsx"
            multiple
            hidden
            onChange={(event) => {
              if (event.target.files) addFiles(event.target.files);
              event.target.value = "";
            }}
          />
        </div>

        {files.length > 0 && (
          <ul className="admin-file-list">
            {files.map((file, index) => (
              <li key={`${file.name}:${file.size}`}>
                <FileSpreadsheet size={18} aria-hidden="true" />
                <span>
                  <strong>{file.name}</strong>
                  <small>{formatSize(file.size)}</small>
                </span>
                <button
                  type="button"
                  className="admin-icon-button danger"
                  aria-label={`Убрать ${file.name}`}
                  onClick={() => removeFile(index)}
                >
                  <Trash2 size={16} />
                </button>
              </li>
            ))}
          </ul>
        )}

        <div className="admin-form-grid import-options">
          <Field label="Сезон" hint="Если сезона нет, укажите даты ниже.">
            <input
              list="admin-season-names"
              value={season}
              onChange={(event) => setSeason(event.target.value)}
              placeholder="Название сезона"
            />
            <datalist id="admin-season-names">
              {seasons.map((item) => (
                <option value={item.name} key={item.id} />
              ))}
            </datalist>
          </Field>
          <Field label="Начало сезона">
            <input
              type="date"
              value={seasonStart}
              onChange={(event) => setSeasonStart(event.target.value)}
            />
          </Field>
          <Field label="Конец сезона">
            <input
              type="date"
              value={seasonEnd}
              onChange={(event) => setSeasonEnd(event.target.value)}
            />
          </Field>
          <Field label="Маршрут" hint="Если не определяется из файла">
            <input
              value={route}
              onChange={(event) => setRoute(event.target.value)}
              placeholder="Номер маршрута"
            />
          </Field>
        </div>

        <fieldset className="admin-day-picker">
          <legend>Типы дней по умолчанию</legend>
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

        <div className="admin-check-row">
          <label>
            <input
              type="checkbox"
              checked={dryRun}
              onChange={(event) => setDryRun(event.target.checked)}
            />
            Проверить без записи
          </label>
          <label>
            <input
              type="checkbox"
              checked={strict}
              onChange={(event) => setStrict(event.target.checked)}
            />
            Предупреждения считать ошибками
          </label>
        </div>

        <details className="admin-advanced">
          <summary>Дополнительно: карта остановок</summary>
          <p>
            JSON-объект «название остановки → id». Нужен, если в файле
            неоднозначные названия.
          </p>
          <textarea
            rows={4}
            value={stationMap}
            onChange={(event) => setStationMap(event.target.value)}
            placeholder={'{"Университет": 2}'}
            spellCheck={false}
          />
        </details>

        <div className="admin-dialog-actions split">
          <p className="admin-hint">
            Импорт не перезаписывает существующие времена и не удаляет данные.
          </p>
          <button
            type="button"
            className="admin-button primary"
            onClick={() => void submit()}
            disabled={busy}
          >
            <UploadCloud size={16} />
            {busy ? "Импортируем…" : "Импортировать"}
          </button>
        </div>
      </section>

      <section className="admin-card">
        <div className="admin-card-heading">
          <div>
            <h2>Результат</h2>
            <p>Отчёт по каждому загруженному файлу</p>
          </div>
          {reports && (
            <button
              type="button"
              className="admin-button ghost"
              onClick={onOpenSchedules}
            >
              Открыть расписания
            </button>
          )}
        </div>

        {!reports ? (
          <div className="admin-empty compact">
            <Info size={20} />
            <strong>Отчёта пока нет</strong>
            <p>Выберите файлы и запустите импорт.</p>
          </div>
        ) : (
          <div className="admin-report-list" aria-live="polite">
            {reports.map((report, index) => {
              const status = reportStatus(report);
              return (
                <article
                  className={`admin-report ${status}`}
                  key={`${report.path}-${index}`}
                >
                  <header>
                    <div className="admin-report-icon">
                      {status === "success" ? (
                        <CheckCircle2 size={20} />
                      ) : (
                        <AlertTriangle size={20} />
                      )}
                    </div>
                    <div>
                      <h3>{report.path}</h3>
                      <p>
                        {reportTitle(report)}
                        {report.routeNumber
                          ? ` · маршрут №${report.routeNumber}`
                          : ""}
                        {report.plate ? ` · ${report.plate}` : ""}
                        {report.seasonName ? ` · ${report.seasonName}` : ""}
                      </p>
                    </div>
                    {dryRun && (
                      <span className="admin-badge dry">пробный режим</span>
                    )}
                  </header>
                  <dl className="admin-report-metrics">
                    <div>
                      <dt>Рейсов</dt>
                      <dd>{report.trips}</dd>
                    </div>
                    <div>
                      <dt>Создано</dt>
                      <dd>{report.variantsCreated}</dd>
                    </div>
                    <div>
                      <dt>Использовано</dt>
                      <dd>{report.variantsReused}</dd>
                    </div>
                    <div>
                      <dt>Добавлено времён</dt>
                      <dd>{report.referenceInserted}</dd>
                    </div>
                    <div>
                      <dt>Пропущено</dt>
                      <dd>{report.referenceSkipped}</dd>
                    </div>
                  </dl>
                  {report.errors.length > 0 && (
                    <details className="admin-report-issues" open>
                      <summary>Ошибки · {report.errors.length}</summary>
                      <ul>
                        {report.errors.map((message) => (
                          <li key={message}>{message}</li>
                        ))}
                      </ul>
                    </details>
                  )}
                  {report.warnings.length > 0 && (
                    <details className="admin-report-issues warning">
                      <summary>
                        Предупреждения · {report.warnings.length}
                      </summary>
                      <ul>
                        {report.warnings.map((message) => (
                          <li key={message}>{message}</li>
                        ))}
                      </ul>
                    </details>
                  )}
                </article>
              );
            })}
          </div>
        )}
      </section>
    </div>
  );
}
