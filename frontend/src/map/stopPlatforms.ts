import type L from "leaflet";
import type { MapStop } from "../transport/model";

export function separateStopPlatforms(
  map: L.Map,
  stops: MapStop[],
  spacing: number,
) {
  const groups = new Map<string, MapStop[]>();
  for (const stop of stops) {
    const name = stop.name.trim().toLowerCase().replace(/\s+/g, " ");
    const group = groups.get(name) ?? [];
    group.push(stop);
    groups.set(name, group);
  }

  const positions = new Map<number, L.LatLng>();
  for (const group of groups.values()) {
    const pairs = group
      .flatMap((first, index) =>
        group.slice(index + 1).map((second) => ({
          first,
          second,
          meters: map.distance(first.position, second.position),
        })),
      )
      .filter(({ meters }) => meters > 0 && meters <= 80)
      .sort((a, b) => a.meters - b.meters);

    for (const { first, second } of pairs) {
      if (positions.has(first.id) || positions.has(second.id)) continue;
      const a = map.project(first.position);
      const b = map.project(second.position);
      const gap = a.distanceTo(b);
      if (!gap || gap >= spacing) continue;
      const shift = b.subtract(a).multiplyBy((spacing - gap) / (gap * 2));
      positions.set(first.id, map.unproject(a.subtract(shift)));
      positions.set(second.id, map.unproject(b.add(shift)));
    }
  }
  return positions;
}
