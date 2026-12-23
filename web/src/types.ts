/** Shapes of API responses; see api/src/himtrails_api/schemas.py. */

export type Difficulty = "easy" | "moderate" | "hard" | "very_hard";

/** min_lon, min_lat, max_lon, max_lat */
export type Bbox = [number, number, number, number];

export type LngLat = [number, number];

export interface RouteRef {
  id: number;
  name: string;
}

/** A named pass, peak, campsite, viewpoint or water source, from GET /places */
export interface Place {
  osm_type: string;
  osm_id: number;
  kind: string;
  name: string;
  ele_m: number | null;
  lon: number;
  lat: number;
  osm_url: string;
}

/** The opening of a Wikipedia article about the place, or about a related one of the same name */
export interface Description {
  text: string;
  title: string;
  url: string;
  license: string;
  license_url: string;
}

/** From GET /places/{osm_type}/{osm_id} */
export interface PlaceDetail extends Omit<Place, "name"> {
  name: string | null;
  description: Description | null;
}

export interface TrailSummary {
  id: number;
  name: string | null;
  highway: string;
  length_m: number;
  gain_m: number | null;
  loss_m: number | null;
  max_ele_m: number | null;
  difficulty: Difficulty | null;
  routes: RouteRef[];
  bbox: Bbox;
}

export interface TrailPage {
  total: number;
  limit: number;
  offset: number;
  items: TrailSummary[];
}

export interface TrailDetail extends TrailSummary {
  surface: string | null;
  sac_scale: string | null;
  access: string | null;
  min_ele_m: number | null;
  max_grade_pct: number | null;
  tags: Record<string, string>;
  osm_url: string;
  geometry: { type: "LineString"; coordinates: LngLat[] };
  /** [distance_m, elevation_m] about every 30 m */
  profile: [number, number][] | null;
  attribution: string[];
}
