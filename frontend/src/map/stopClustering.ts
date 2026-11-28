import type L from "leaflet";
import type { MapStop } from "../transport/model";

const groupRadius = 42;
const detailZoom = 15.5;

export interface StopCluster {
  position: MapStop["position"];
  stops: MapStop[];
}

interface StopGroup {
  anchor: L.Point;
  stops: MapStop[];
}

export function groupStops(map: L.Map, stops: MapStop[], selectedId?: number) {
  if (map.getZoom() >= detailZoom) return { singles: stops, clusters: [] };

  const singles: MapStop[] = [];
  const groups: StopGroup[] = [];
  const grid = new Map<string, StopGroup[]>();

  for (const stop of stops) {
    if (stop.id === selectedId) {
      singles.push(stop);
      continue;
    }
    const anchor = map.project(stop.position);
    const column = Math.floor(anchor.x / groupRadius);
    const row = Math.floor(anchor.y / groupRadius);
    let nearest: StopGroup | undefined;
    let distance = groupRadius;
    for (let x = column - 1; x <= column + 1; x++) {
      for (let y = row - 1; y <= row + 1; y++) {
        for (const group of grid.get(`${x}:${y}`) ?? []) {
          const gap = anchor.distanceTo(group.anchor);
          if (gap >= distance) continue;
          nearest = group;
          distance = gap;
        }
      }
    }
    if (nearest) {
      nearest.stops.push(stop);
    } else {
      const group = { anchor, stops: [stop] };
      const key = `${column}:${row}`;
      const cell = grid.get(key) ?? [];
      cell.push(group);
      grid.set(key, cell);
      groups.push(group);
    }
  }

  const clusters: StopCluster[] = [];
  for (const { stops } of groups) {
    if (stops.length === 1) singles.push(stops[0]);
    else clusters.push({ position: stops[0].position, stops });
  }
  return { singles, clusters };
}
