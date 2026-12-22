import type { ExpressionSpecification } from "maplibre-gl";

import { DIFFICULTY } from "./format";
import type { Bbox, Difficulty } from "./types";

export type Sort = "name" | "length" | "-length" | "gain" | "-gain";

export interface Filters {
  q: string;
  difficulty: Difficulty[];
  highway: string[];
  /** Only trails with a name of their own or on a named route */
  named: boolean;
  minLengthKm: number | null;
  maxLengthKm: number | null;
  minGainM: number | null;
  maxGainM: number | null;
  sort: Sort;
}

export const DEFAULT_FILTERS: Filters = {
  q: "",
  difficulty: [],
  highway: [],
  named: false,
  minLengthKm: null,
  maxLengthKm: null,
  minGainM: null,
  maxGainM: null,
  sort: "name",
};

/** The search, or "" if it is too short to look for: the API needs at least two characters. */
export function searchText(filters: Filters): string {
  const q = filters.q.trim();
  return q.length >= 2 ? q : "";
}

/** Query string for GET /trails. */
export function trailsQuery(filters: Filters, bbox: Bbox | null, offset = 0, limit = 20): string {
  const params = new URLSearchParams();
  const q = searchText(filters);
  if (q) params.set("q", q);
  if (bbox) params.set("bbox", bbox.map((value) => value.toFixed(5)).join(","));
  for (const level of filters.difficulty) params.append("difficulty", level);
  for (const type of filters.highway) params.append("highway", type);
  if (filters.named) params.set("named", "true");
  const numbers: [string, number | null][] = [
    ["min_length_km", filters.minLengthKm],
    ["max_length_km", filters.maxLengthKm],
    ["min_gain_m", filters.minGainM],
    ["max_gain_m", filters.maxGainM],
  ];
  for (const [key, value] of numbers) if (value !== null) params.set(key, String(value));
  if (filters.sort !== "name") params.set("sort", filters.sort);
  params.set("limit", String(limit));
  if (offset) params.set("offset", String(offset));
  return params.toString();
}

/**
 * The same filters as a map style expression over trail tile properties, so the map shows the
 * trails the list does. Text search is left to the list.
 */
export function mapFilter(filters: Filters): ExpressionSpecification | null {
  const conditions: ExpressionSpecification[] = [];
  if (filters.difficulty.length) {
    const levels = filters.difficulty.map((d) => DIFFICULTY[d].level);
    conditions.push(["in", ["get", "difficulty"], ["literal", levels]]);
  }
  if (filters.highway.length) {
    conditions.push(["in", ["get", "highway"], ["literal", filters.highway]]);
  }
  if (filters.named) conditions.push(["has", "name"]);
  if (filters.minLengthKm !== null) {
    conditions.push([">=", ["get", "length_m"], filters.minLengthKm * 1000]);
  }
  if (filters.maxLengthKm !== null) {
    conditions.push(["<=", ["get", "length_m"], filters.maxLengthKm * 1000]);
  }
  // Like the API, a gain filter leaves out trails without elevation.
  if (filters.minGainM !== null) {
    conditions.push(["all", ["has", "gain_m"], [">=", ["get", "gain_m"], filters.minGainM]]);
  }
  if (filters.maxGainM !== null) {
    conditions.push(["all", ["has", "gain_m"], ["<=", ["get", "gain_m"], filters.maxGainM]]);
  }
  return conditions.length ? ["all", ...conditions] : null;
}

export function isDefault(filters: Filters): boolean {
  return JSON.stringify(filters) === JSON.stringify(DEFAULT_FILTERS);
}
