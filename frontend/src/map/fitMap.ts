import L from "leaflet";

export function fitMap(
  map: L.Map,
  bounds: L.LatLngBounds,
  directory: HTMLElement | null,
) {
  const compact = map.getSize().x < 720;
  const cover = directory?.getBoundingClientRect();
  map.fitBounds(bounds, {
    paddingTopLeft: compact ? [21, 84] : [42, 86],
    paddingBottomRight: compact
      ? [35, cover ? cover.height + 39 : 85]
      : [cover ? cover.width + 51 : 94, 86],
    maxZoom: 14,
    animate: false,
  });
}
