import L, { type LatLngTuple } from "leaflet";

export function projectDirection(
  map: L.Map,
  path: LatLngTuple[],
  offsetPixels: number,
) {
  const points: L.Point[] = [];
  for (const position of path) {
    const point = map.project(position);
    if (!points.at(-1)?.equals(point)) points.push(point);
  }
  if (points.length < 2) return { line: path, arrows: [] };

  // Shift to the right of travel, so reversed paths separate on shared roads.
  const normals = points.slice(1).map((point, index) => {
    const delta = point.subtract(points[index]);
    return L.point(-delta.y, delta.x).divideBy(Math.hypot(delta.x, delta.y));
  });
  const line = points.map((point, index) => {
    const normal = normals[index] ?? normals[index - 1];
    const joint =
      index > 0 && index < points.length - 1
        ? normal.add(normals[index - 1])
        : normal;
    const length = Math.hypot(joint.x, joint.y);
    return length > 0.001
      ? point.add(joint.multiplyBy(offsetPixels / length))
      : point;
  });

  const edges = line
    .slice(1)
    .map((point, index) => point.distanceTo(line[index]));
  const total = edges.reduce((distance, length) => distance + length, 0);
  const spacing = Math.max(100, total / 9);
  const arrows: { position: L.LatLng; angle: number }[] = [];
  let markerAt = Math.min(spacing / 2, total / 2);
  let traveled = 0;
  for (const [index, length] of edges.entries()) {
    if (!length) continue;
    const from = line[index];
    const delta = line[index + 1].subtract(from);
    while (total >= 50 && markerAt <= traveled + length) {
      const point = from.add(delta.multiplyBy((markerAt - traveled) / length));
      arrows.push({
        position: map.unproject(point),
        angle: (Math.atan2(delta.y, delta.x) * 180) / Math.PI,
      });
      markerAt += spacing;
    }
    traveled += length;
  }
  return {
    line: offsetPixels ? line.map((point) => map.unproject(point)) : path,
    arrows,
  };
}
