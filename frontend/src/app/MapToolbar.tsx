import {
  BusFront,
  ChartNoAxesCombined,
  List,
  Map as MapIcon,
  MapPin,
  Menu,
  Route as RouteIcon,
  SlidersHorizontal,
  X,
} from "lucide-react";
import { useEffect, useRef, useState } from "react";
import type { MapLayer, MapPanel } from "../map/types";

const layers = [
  { id: "scheme", label: "Схема", name: "Схема маршрутов", icon: MapIcon },
  {
    id: "route",
    label: "Тепло · маршруты",
    name: "Тепловая карта по маршрутам",
    icon: BusFront,
  },
  {
    id: "stop",
    label: "Тепло · остановки",
    name: "Тепловая карта по остановкам",
    icon: MapPin,
  },
] as const;

export function MapToolbar({
  demo,
  onToggleSource,
  layer,
  onLayer,
  panel,
  onPanel,
  onClosePanel,
  dialogOpen,
  showAll,
  onToggleAllRoutes,
  showVehicles,
  onToggleVehicles,
}: {
  demo: boolean;
  onToggleSource: () => void;
  layer: MapLayer;
  onLayer: (layer: MapLayer) => void;
  panel: MapPanel | null;
  onPanel: (panel: MapPanel) => void;
  onClosePanel: () => void;
  dialogOpen: boolean;
  showAll: boolean;
  onToggleAllRoutes: () => void;
  showVehicles: boolean;
  onToggleVehicles: () => void;
}) {
  const [menuOpen, setMenuOpen] = useState(false);
  const menuControls = useRef<HTMLDivElement>(null);
  const menuButton = useRef<HTMLButtonElement>(null);
  function closeMapMenu() {
    setMenuOpen(false);
    menuButton.current?.focus();
  }

  useEffect(() => {
    if ((!panel && !menuOpen) || dialogOpen) return;
    function closeOnEscape(event: KeyboardEvent) {
      if (event.key !== "Escape" || event.defaultPrevented) return;
      if (menuOpen) closeMapMenu();
      else onClosePanel();
    }
    function closeOnOutsidePress(event: PointerEvent) {
      if (
        event.target instanceof Node &&
        !menuControls.current?.contains(event.target)
      ) {
        setMenuOpen(false);
      }
    }
    window.addEventListener("keydown", closeOnEscape);
    if (menuOpen) window.addEventListener("pointerdown", closeOnOutsidePress);
    return () => {
      window.removeEventListener("keydown", closeOnEscape);
      window.removeEventListener("pointerdown", closeOnOutsidePress);
    };
  }, [menuOpen, panel, dialogOpen, onClosePanel]);

  function choose(action: () => void) {
    if (menuOpen) closeMapMenu();
    action();
  }

  return (
    <header className="map-hud">
      <div className="map-brand">
        <span className="map-brand-icon">
          <BusFront size={21} aria-hidden="true" />
        </span>
        <div>
          <h1>Surbus</h1>
          <p>Карта Сургута</p>
        </div>
        <div
          className="map-source-switch"
          role="group"
          aria-label="Источник данных"
        >
          <button
            type="button"
            aria-pressed={!demo}
            onClick={() => {
              if (demo) onToggleSource();
            }}
          >
            API
          </button>
          <button
            type="button"
            aria-pressed={demo}
            onClick={() => {
              if (!demo) onToggleSource();
            }}
          >
            Демо
          </button>
        </div>
      </div>
      <div className="map-hud-controls" ref={menuControls}>
        <button
          type="button"
          className="map-mobile-menu-button"
          aria-label="Меню карты"
          aria-expanded={menuOpen}
          aria-controls="map-hud-actions"
          ref={menuButton}
          onClick={() => setMenuOpen((open) => !open)}
        >
          {menuOpen ? (
            <X size={21} aria-hidden="true" />
          ) : (
            <Menu size={21} aria-hidden="true" />
          )}
        </button>
        <div
          className={`map-hud-actions${menuOpen ? " is-open" : ""}`}
          id="map-hud-actions"
        >
          <div className="layer-switcher" role="group" aria-label="Слой карты">
            <p className="map-mobile-menu-heading" aria-hidden="true">
              Слои карты
            </p>
            {layers.map(({ id, name, label, icon: Icon }) => (
              <button
                key={id}
                aria-label={name}
                aria-pressed={layer === id}
                title={
                  !demo && id !== "scheme" ? "Тестовая статистика" : undefined
                }
                onClick={() => choose(() => onLayer(id))}
              >
                <Icon size={16} aria-hidden="true" />
                {label}
              </button>
            ))}
          </div>
          <div className="map-tools" role="group" aria-label="Панели карты">
            <p className="map-mobile-menu-heading" aria-hidden="true">
              Инструменты
            </p>
            <button
              aria-label="Фильтры"
              aria-expanded={panel === "settings"}
              aria-controls="map-settings"
              onClick={() => choose(() => onPanel("settings"))}
            >
              <SlidersHorizontal size={18} aria-hidden="true" />
              <span>Фильтры</span>
            </button>
            <button
              aria-label="Маршруты и остановки"
              aria-expanded={panel === "objects"}
              aria-controls="map-objects"
              onClick={() => choose(() => onPanel("objects"))}
            >
              <List size={18} aria-hidden="true" />
              <span>Объекты</span>
            </button>
            <button
              aria-label="Аналитика"
              aria-expanded={panel === "analytics"}
              aria-controls="map-analytics"
              onClick={() => choose(() => onPanel("analytics"))}
            >
              <ChartNoAxesCombined size={18} aria-hidden="true" />
              <span>Аналитика</span>
            </button>
            {!demo && (
              <>
                <button
                  aria-label="Все маршруты"
                  aria-pressed={showAll}
                  onClick={() => choose(onToggleAllRoutes)}
                >
                  <RouteIcon size={18} aria-hidden="true" />
                  <span>Все маршруты</span>
                </button>
                <button
                  aria-label="Автобусы"
                  aria-pressed={showVehicles}
                  onClick={() => choose(onToggleVehicles)}
                >
                  <BusFront size={18} aria-hidden="true" />
                  <span>Автобусы</span>
                </button>
              </>
            )}
          </div>
        </div>
      </div>
    </header>
  );
}
