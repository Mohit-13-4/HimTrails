import { absoluteUrl, API_URL } from "./config";
import { type Filters, trailsQuery } from "./filters";
import { placePath } from "./placeKey";
import type { Bbox, Place, PlaceDetail, TrailDetail, TrailPage } from "./types";

export class ApiError extends Error {}

async function getJson<T>(path: string, signal?: AbortSignal, thing = "page"): Promise<T> {
  let response: Response;
  try {
    response = await fetch(`${API_URL}${path}`, { signal });
  } catch (error) {
    if (error instanceof DOMException && error.name === "AbortError") throw error;
    throw new ApiError("Can't reach the HimTrails API. Is it running?");
  }
  if (response.status === 404) throw new ApiError(`This ${thing} doesn't exist (any more).`);
  if (!response.ok) throw new ApiError(`The API answered ${response.status}.`);
  return (await response.json()) as T;
}

export function fetchTrails(
  filters: Filters,
  bbox: Bbox | null,
  offset: number,
  signal?: AbortSignal,
): Promise<TrailPage> {
  return getJson<TrailPage>(`/trails?${trailsQuery(filters, bbox, offset)}`, signal);
}

/** Places whose name matches the search, best first. */
export function fetchPlaces(q: string, signal?: AbortSignal): Promise<Place[]> {
  return getJson<Place[]>(`/places?${new URLSearchParams({ q, limit: "5" })}`, signal);
}

export function fetchTrail(id: number, signal?: AbortSignal): Promise<TrailDetail> {
  return getJson<TrailDetail>(`/trails/${id}`, signal, "trail");
}

/** One place, by its key; see placeKey.ts. */
export function fetchPlace(key: string, signal?: AbortSignal): Promise<PlaceDetail> {
  return getJson<PlaceDetail>(`/places/${placePath(key)}`, signal, "place");
}

export function gpxUrl(id: number): string {
  return `${API_URL}/trails/${id}/gpx`;
}

/** Tile URL template for the map. Built by hand: new URL() would escape the braces. */
export function tilesUrl(): string {
  return `${absoluteUrl(`${API_URL}/`)}tiles/{z}/{x}/{y}.mvt`;
}

export function isAbort(error: unknown): boolean {
  return error instanceof DOMException && error.name === "AbortError";
}
