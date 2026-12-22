import type { LngLat } from "./types";

const EARTH_RADIUS_M = 6371008.8;
const radians = (degrees: number) => (degrees * Math.PI) / 180;

/** Great-circle distance in metres. Within 0.5% of the ellipsoid lengths the API uses. */
export function haversine([lon1, lat1]: LngLat, [lon2, lat2]: LngLat): number {
  const a =
    Math.sin(radians(lat2 - lat1) / 2) ** 2 +
    Math.cos(radians(lat1)) * Math.cos(radians(lat2)) * Math.sin(radians(lon2 - lon1) / 2) ** 2;
  return 2 * EARTH_RADIUS_M * Math.asin(Math.sqrt(a));
}

/** The point `distance` metres along a line, clamped to its ends. */
export function pointAtDistance(line: LngLat[], distance: number): LngLat {
  let travelled = 0;
  for (let i = 1; i < line.length; i++) {
    const step = haversine(line[i - 1], line[i]);
    if (travelled + step >= distance) {
      const f = step === 0 ? 0 : Math.max(0, distance - travelled) / step;
      const [lon1, lat1] = line[i - 1];
      const [lon2, lat2] = line[i];
      return [lon1 + (lon2 - lon1) * f, lat1 + (lat2 - lat1) * f];
    }
    travelled += step;
  }
  return line[line.length - 1];
}

/** The box shrunk by `fraction` of its width and height on each side. */
export function inset(
  [w, s, e, n]: [number, number, number, number],
  fraction: number,
): [number, number, number, number] {
  const dx = (e - w) * fraction;
  const dy = (n - s) * fraction;
  return [w + dx, s + dy, e - dx, n - dy];
}

/** Whether `inner` lies entirely within `outer`. */
export function contains(
  outer: [number, number, number, number],
  inner: [number, number, number, number],
) {
  return (
    inner[0] >= outer[0] && inner[1] >= outer[1] && inner[2] <= outer[2] && inner[3] <= outer[3]
  );
}
