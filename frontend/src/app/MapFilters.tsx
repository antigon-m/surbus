import {
  BusFront,
  CalendarDays,
  ChevronDown,
  Clock3,
  MapPin,
  RotateCcw,
  X,
  type LucideIcon,
} from "lucide-react";
import type { ReactNode } from "react";
import { dayParts, type MonthOption } from "../analytics/calendar";
import { DirectionFilter } from "../map/DirectionFilter";
import type { MapRoute, MapStop, RouteDirection } from "../transport/model";

function Filter({
  label,
  icon: Icon,
  value,
  onChange,
  children,
}: {
  label: string;
  icon: LucideIcon;
  value: string;
  onChange: (value: string) => void;
  children: ReactNode;
}) {
  return (
    <label className="filter">
      <span>{label}</span>
      <span className="select-wrap">
        <Icon size={16} aria-hidden="true" />
        <select
          value={value}
          onChange={(event) => onChange(event.target.value)}
        >
          {children}
        </select>
        <ChevronDown className="chevron" size={14} aria-hidden="true" />
      </span>
    </label>
  );
}

export function MapFilters({
  monthId,
  monthOptions,
  dayType,
  partId,
  routeId,
  stopId,
  routes,
  stops,
  directions,
  directionId,
  onMonth,
  onDayType,
  onPart,
  onRoute,
  onDirection,
  onStop,
  onReset,
  onClose,
}: {
  monthId: string;
  monthOptions: MonthOption[];
  dayType: string;
  partId: string;
  routeId: string;
  stopId: string;
  routes: MapRoute[];
  stops: MapStop[];
  directions: RouteDirection[];
  directionId: string;
  onMonth: (value: string) => void;
  onDayType: (value: string) => void;
  onPart: (value: string) => void;
  onRoute: (value: string) => void;
  onDirection: (value: string) => void;
  onStop: (value: string) => void;
  onReset: () => void;
  onClose: () => void;
}) {
  return (
    <section
      className="floating-panel settings-panel"
      id="map-settings"
      aria-labelledby="settings-title"
    >
      <div className="floating-panel-heading">
        <h2 id="settings-title">Фильтры карты</h2>
        <button
          className="map-icon-button"
          aria-label="Закрыть фильтры"
          onClick={onClose}
        >
          <X size={17} />
        </button>
      </div>
      <section className="overlay-filters" aria-label="Фильтры карты">
        <Filter
          label="Месяц"
          icon={CalendarDays}
          value={monthId}
          onChange={onMonth}
        >
          {monthOptions.map((item) => (
            <option value={item.id} key={item.id}>
              {item.label}
            </option>
          ))}
        </Filter>
        <Filter
          label="Тип дня"
          icon={Clock3}
          value={dayType}
          onChange={onDayType}
        >
          <option value="">Все дни</option>
          <option value="weekdays">Будни</option>
          <option value="weekends">Выходные</option>
        </Filter>
        <Filter
          label="Маршрут"
          icon={BusFront}
          value={routeId}
          onChange={onRoute}
        >
          <option value="">Все маршруты</option>
          {routes.map((route) => (
            <option key={route.id} value={route.id}>
              №{route.number} · {route.name}
            </option>
          ))}
        </Filter>
        <DirectionFilter
          directions={directions}
          value={directionId}
          onChange={onDirection}
        />
        <Filter
          label="Остановка"
          icon={MapPin}
          value={stopId}
          onChange={onStop}
        >
          <option value="">Все остановки</option>
          {stops.map((stop) => (
            <option key={stop.id} value={stop.id}>
              {stop.label ?? stop.name}
            </option>
          ))}
        </Filter>
        <Filter
          label="Время суток"
          icon={Clock3}
          value={partId}
          onChange={onPart}
        >
          <option value="">Весь день</option>
          {dayParts.map((part) => (
            <option key={part.id} value={part.id}>
              {part.label}
            </option>
          ))}
        </Filter>
        <button className="reset-button" onClick={onReset}>
          <RotateCcw size={15} /> Сбросить
        </button>
      </section>
    </section>
  );
}
