import { INITIAL_VIEW } from "./config";

/** The URL hash parameter MapLibre keeps the map position in: #map=zoom/lat/lon */
export const HASH_NAME = "map";

/**
 * The view saved in the URL, or the default one.
 *
 * Read before the map is created: MapLibre deletes its hash parameter when a map is removed,
 * which React does once in development (StrictMode) before creating it again.
 */
export function initialView(hash = window.location.hash): typeof INITIAL_VIEW {
  const parts = (new URLSearchParams(hash.replace(/^#/, "")).get(HASH_NAME) ?? "")
    .split("/")
    .map(Number);
  const [zoom, lat, lon] = parts;
  const valid =
    parts.length >= 3 &&
    parts.every(Number.isFinite) &&
    zoom >= 0 &&
    zoom <= 22 &&
    Math.abs(lat) <= 85 &&
    Math.abs(lon) <= 180;
  return valid ? { center: [lon, lat], zoom } : INITIAL_VIEW;
}
