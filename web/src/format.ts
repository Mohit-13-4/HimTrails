import type { Difficulty, PlaceDetail, TrailSummary } from "./types";

export const DIFFICULTIES: Difficulty[] = ["easy", "moderate", "hard", "very_hard"];

/** Level as stored in map tiles, label and colour (as on ski and trail maps). */
export const DIFFICULTY: Record<Difficulty, { level: number; label: string; color: string }> = {
  easy: { level: 1, label: "Easy", color: "#2e7d32" },
  moderate: { level: 2, label: "Moderate", color: "#1565c0" },
  hard: { level: 3, label: "Hard", color: "#c62828" },
  very_hard: { level: 4, label: "Very hard", color: "#212121" },
};
export const UNRATED_COLOR = "#757575";

export const HIGHWAYS = ["path", "track", "footway", "steps", "bridleway"];
export const HIGHWAY_LABELS: Record<string, string> = {
  path: "Path",
  track: "Track",
  footway: "Footway",
  steps: "Steps",
  bridleway: "Bridleway",
};

/** OpenStreetMap's SAC hiking scale, T1 to T6 */
export const SAC_SCALE_LABELS: Record<string, string> = {
  hiking: "T1 · Hiking",
  mountain_hiking: "T2 · Mountain hiking",
  demanding_mountain_hiking: "T3 · Demanding mountain hiking",
  alpine_hiking: "T4 · Alpine hiking",
  demanding_alpine_hiking: "T5 · Demanding alpine hiking",
  difficult_alpine_hiking: "T6 · Difficult alpine hiking",
};

const number = new Intl.NumberFormat("en-IN", { maximumFractionDigits: 0 });

export const PLACE_KIND_LABELS: Record<string, string> = {
  pass: "Pass",
  peak: "Peak",
  camp_site: "Campsite",
  viewpoint: "Viewpoint",
  water: "Water source",
};

export function placeTitle(place: Pick<PlaceDetail, "name" | "kind">): string {
  return place.name ?? `Unnamed ${(PLACE_KIND_LABELS[place.kind] ?? "place").toLowerCase()}`;
}

export function formatDistance(metres: number): string {
  if (metres < 1000) return `${number.format(metres)} m`;
  const km = metres / 1000;
  return `${km < 10 ? km.toFixed(1) : number.format(km)} km`;
}

export function formatHeight(metres: number | null): string {
  return metres === null ? "–" : `${number.format(metres)} m`;
}

/** A trail's own name, else the first route it belongs to, else its type. */
export function trailTitle(trail: Pick<TrailSummary, "name" | "routes" | "highway">): string {
  return (
    trail.name ??
    trail.routes[0]?.name ??
    `Unnamed ${(HIGHWAY_LABELS[trail.highway] ?? trail.highway).toLowerCase()}`
  );
}
