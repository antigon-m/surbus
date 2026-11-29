import { AlertTriangle, X } from "lucide-react";
import { useEffect, useId, useRef, type ReactNode } from "react";
import type { ScheduleVariant } from "./types";

export function errorMessage(error: unknown): string {
  if (error instanceof Error && error.message) return error.message;
  return "Не удалось выполнить запрос";
}

export function formatTime(value: string): string {
  return value.slice(0, 5);
}

export function timeInputValue(value: string): string {
  return value.slice(0, 5);
}

export function serviceMinute(value: string): number {
  const [hours, minutes] = value.split(":").map(Number);
  return (hours * 60 + minutes - 3 * 60 + 24 * 60) % (24 * 60);
}

export function timeAfter(value: string, minutes: number): string {
  const [hours, mins] = value.split(":").map(Number);
  const total = (hours * 60 + mins + minutes) % (24 * 60);
  return `${String(Math.floor(total / 60)).padStart(2, "0")}:${String(
    total % 60,
  ).padStart(2, "0")}`;
}

export function isAfterMidnight(value: string): boolean {
  return value.slice(0, 2) < "03";
}

export function formatDate(value: string): string {
  const [year, month, day] = value.split("-").map(Number);
  return new Intl.DateTimeFormat("ru-RU", {
    day: "numeric",
    month: "long",
    year: "numeric",
    timeZone: "UTC",
  }).format(new Date(Date.UTC(year, month - 1, day)));
}

export function formatShortDate(value: string): string {
  const [year, month, day] = value.split("-").map(Number);
  return new Intl.DateTimeFormat("ru-RU", {
    day: "2-digit",
    month: "2-digit",
    year: "numeric",
    timeZone: "UTC",
  }).format(new Date(Date.UTC(year, month - 1, day)));
}

export function DayBadges({
  variant,
  compact = false,
}: {
  variant: Pick<
    ScheduleVariant,
    "isForLaborDays" | "isForSaturdays" | "isForSundaysHolydays"
  >;
  compact?: boolean;
}) {
  return (
    <span className={`admin-days${compact ? " compact" : ""}`}>
      {variant.isForLaborDays && <span className="admin-day labor">Будни</span>}
      {variant.isForSaturdays && <span className="admin-day saturday">Сб</span>}
      {variant.isForSundaysHolydays && (
        <span className="admin-day sunday">Вс/празд.</span>
      )}
    </span>
  );
}

export function Modal({
  title,
  onClose,
  children,
  wide = false,
}: {
  title: string;
  onClose: () => void;
  children: ReactNode;
  wide?: boolean;
}) {
  const dialog = useRef<HTMLDialogElement>(null);
  const titleId = useId();

  useEffect(() => {
    const element = dialog.current;
    element?.showModal();
    return () => element?.close();
  }, []);

  return (
    <dialog
      ref={dialog}
      className={`admin-dialog${wide ? " wide" : ""}`}
      aria-labelledby={titleId}
      onCancel={(event) => {
        event.preventDefault();
        onClose();
      }}
      onClick={(event) => {
        if (event.target === event.currentTarget) onClose();
      }}
    >
      <div className="admin-dialog-content">
        <header className="admin-dialog-header">
          <h2 id={titleId}>{title}</h2>
          <button
            type="button"
            className="admin-icon-button"
            aria-label="Закрыть"
            onClick={onClose}
          >
            <X size={19} />
          </button>
        </header>
        {children}
      </div>
    </dialog>
  );
}

export function Field({
  label,
  children,
  hint,
}: {
  label: string;
  children: ReactNode;
  hint?: ReactNode;
}) {
  return (
    <label className="admin-field">
      <span>{label}</span>
      {children}
      {hint && <small>{hint}</small>}
    </label>
  );
}

export function ErrorBanner({
  message,
  onRetry,
}: {
  message: string;
  onRetry?: () => void;
}) {
  return (
    <div className="admin-banner error" role="alert">
      <AlertTriangle size={18} aria-hidden="true" />
      <span>{message}</span>
      {onRetry && (
        <button type="button" className="admin-button ghost" onClick={onRetry}>
          Повторить
        </button>
      )}
    </div>
  );
}

export function EmptyState({
  title,
  description,
  action,
}: {
  title: string;
  description?: string;
  action?: ReactNode;
}) {
  return (
    <div className="admin-empty">
      <strong>{title}</strong>
      {description && <p>{description}</p>}
      {action}
    </div>
  );
}
