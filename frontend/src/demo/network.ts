import type { MapNetwork } from "../transport/model";
import { routeGeometry, stopLocations } from "./cityGeometry";

const stops = [
  "ЖК Новин",
  "Музейный центр",
  "Дом Советов",
  "Улица Геологическая",
  "ТРЦ Аура",
  "Набережный проспект",
].map((name, id) => ({ id, name }));

export const demoRoutes = [
  { id: 5, name: "Новин — Набережный проспект", stops: [0, 2, 5], rate: 88 },
  { id: 8, name: "Аура — Дом Советов", stops: [4, 3, 2], rate: 79 },
  { id: 12, name: "Новин — Музейный центр", stops: [0, 2, 1], rate: 71 },
  {
    id: 24,
    name: "Геологическая — Набережный проспект",
    stops: [3, 1, 5],
    rate: 94,
  },
  {
    id: 28,
    name: "Аура — Музейный центр",
    stops: [4, 2, 1],
    rate: 89,
  },
  { id: 45, name: "Новин — Геологическая", stops: [0, 5, 3], rate: 92 },
];

export const demoNetwork: MapNetwork = {
  stops: stops.map((stop) => ({ ...stop, position: stopLocations[stop.id] })),
  routes: demoRoutes.map(({ id, name, stops: stopIds }) => ({
    id,
    name,
    stopIds,
    number: String(id),
    color: routeGeometry[id].color,
    paths: [routeGeometry[id].path],
    label: routeGeometry[id].label,
  })),
};
