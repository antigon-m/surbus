import { ChevronDown, MoveHorizontal } from "lucide-react";
import type { RouteDirection } from "../transport/model";

export function DirectionFilter({
  directions,
  value,
  onChange,
}: {
  directions: RouteDirection[];
  value: string;
  onChange: (value: string) => void;
}) {
  if (directions.length < 2) return null;
  return (
    <label className="filter map-direction-filter">
      <span>Направление на карте</span>
      <span className="select-wrap">
        <MoveHorizontal size={16} aria-hidden="true" />
        <select
          value={value}
          onChange={(event) => onChange(event.target.value)}
        >
          <option value="">Все направления</option>
          {directions.map(({ id, label }) => (
            <option key={id} value={id}>
              {label}
            </option>
          ))}
        </select>
        <ChevronDown className="chevron" size={14} aria-hidden="true" />
      </span>
    </label>
  );
}
