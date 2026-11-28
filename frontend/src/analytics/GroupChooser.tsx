import type { Group } from "./model";

export function GroupChooser({
  label,
  value,
  onChange,
}: {
  label: string;
  value: Group;
  onChange: (group: Group) => void;
}) {
  return (
    <div className="segmented" role="group" aria-label={label}>
      <button
        aria-pressed={value === "route"}
        onClick={() => onChange("route")}
      >
        Маршруты
      </button>
      <button aria-pressed={value === "stop"} onClick={() => onChange("stop")}>
        Остановки
      </button>
    </div>
  );
}
