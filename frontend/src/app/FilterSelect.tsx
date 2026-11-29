import { ChevronDown, type LucideIcon } from "lucide-react";
import type { ReactNode } from "react";

export function FilterSelect({
  label,
  icon: Icon,
  value,
  onChange,
  children,
  disabled,
}: {
  label: string;
  icon: LucideIcon;
  value: string;
  onChange: (value: string) => void;
  children: ReactNode;
  disabled?: boolean;
}) {
  return (
    <label className="filter">
      <span>{label}</span>
      <span className="select-wrap">
        <Icon size={16} aria-hidden="true" />
        <select
          value={value}
          onChange={(event) => onChange(event.target.value)}
          disabled={disabled}
        >
          {children}
        </select>
        <ChevronDown className="chevron" size={14} aria-hidden="true" />
      </span>
    </label>
  );
}
