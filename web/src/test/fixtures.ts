import type { Place, PlaceDetail, TrailDetail, TrailSummary } from "../types";

export const HAMTA: TrailSummary = {
  id: 63521811,
  name: "Hamta Pass Trek",
  highway: "path",
  length_m: 16285,
  gain_m: 1735,
  loss_m: 1346,
  max_ele_m: 4295,
  difficulty: "very_hard",
  routes: [{ id: 11230779, name: "Hampta Pass" }],
  bbox: [77.25638, 32.2693, 77.38033, 32.31039],
};

export const UNNAMED: TrailSummary = {
  id: 42,
  name: null,
  highway: "track",
  length_m: 850,
  gain_m: null,
  loss_m: null,
  max_ele_m: null,
  difficulty: null,
  routes: [],
  bbox: [77.1, 32.1, 77.11, 32.11],
};

export const PIN_PARVATI: Place = {
  osm_type: "node",
  osm_id: 5522512858,
  kind: "pass",
  name: "Pin Parvati Pass",
  ele_m: 5319,
  lon: 77.84442,
  lat: 31.83548,
  osm_url: "https://www.openstreetmap.org/node/5522512858",
};

export const CHANSHAL: PlaceDetail = {
  osm_type: "node",
  osm_id: 6532596618,
  kind: "peak",
  name: "Chansal peak",
  ele_m: 4020,
  lon: 77.9939,
  lat: 31.2135,
  osm_url: "https://www.openstreetmap.org/node/6532596618",
  description: {
    text: "The pass sits atop Chanshal Peak.",
    title: "Chanshal Pass",
    url: "https://en.wikipedia.org/wiki/Chanshal_Pass",
    license: "CC BY-SA 4.0",
    license_url: "https://creativecommons.org/licenses/by-sa/4.0/",
  },
};

export const SPRING: PlaceDetail = {
  osm_type: "node",
  osm_id: 5,
  kind: "water",
  name: null,
  ele_m: null,
  lon: 77.2,
  lat: 32.2,
  osm_url: "https://www.openstreetmap.org/node/5",
  description: null,
};

export function detail(summary: TrailSummary, changes: Partial<TrailDetail> = {}): TrailDetail {
  return {
    ...summary,
    surface: "ground",
    sac_scale: "mountain_hiking",
    access: null,
    min_ele_m: summary.max_ele_m === null ? null : summary.max_ele_m - 1300,
    max_grade_pct: 53.9,
    tags: { highway: summary.highway },
    osm_url: `https://www.openstreetmap.org/way/${summary.id}`,
    geometry: {
      type: "LineString",
      coordinates: [
        [77.0, 32.0],
        [77.0, 32.01],
      ],
    },
    profile: [
      [0, 3000],
      [556, 3100],
      [1112, 3050],
    ],
    attribution: ["© OpenStreetMap contributors"],
    ...changes,
  };
}

/** A fetch stand-in that answers from a table of URL path → JSON body. */
export function fakeApi(routes: Record<string, unknown>) {
  const calls: string[] = [];
  const fetch = async (input: RequestInfo | URL) => {
    const url = new URL(String(input), "http://localhost");
    calls.push(`${url.pathname}${url.search}`);
    const body = routes[url.pathname];
    if (body === undefined) return new Response("{}", { status: 404 });
    if (body instanceof Error) throw body;
    return new Response(JSON.stringify(body), { headers: { "Content-Type": "application/json" } });
  };
  return { fetch, calls };
}
