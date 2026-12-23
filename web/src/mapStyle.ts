import { layers as basemapLayers, namedFlavor } from "@protomaps/basemaps";
import type {
  ExpressionSpecification,
  FilterSpecification,
  LayerSpecification,
  StyleSpecification,
} from "maplibre-gl";

import { OSM_COPYRIGHT, TRAILS_MIN_ZOOM } from "./config";
import { DIFFICULTY, UNRATED_COLOR } from "./format";

/** Layers that draw trails from the tiles; the map's filters apply to all of them. */
/** Our layer ids start with ht- so they can never clash with the basemap's. */
export const TRAIL_LAYERS = ["ht-trails-casing", "ht-trails", "ht-trail-labels"];
/** Layers that draw places, which can be clicked */
export const PLACE_LAYERS = ["ht-pois", "ht-poi-labels"];

const EMPTY = { type: "FeatureCollection" as const, features: [] };

const difficultyColor: ExpressionSpecification = [
  "match",
  ["get", "difficulty"],
  ...Object.values(DIFFICULTY).flatMap(({ level, color }) => [level, color]),
  UNRATED_COLOR,
] as unknown as ExpressionSpecification;

const highlighted: ExpressionSpecification = ["boolean", ["feature-state", "highlight"], false];

/** Line width growing with zoom, twice as wide for a highlighted trail. */
function width(stops: [number, number][]): ExpressionSpecification {
  return [
    "interpolate",
    ["linear"],
    ["zoom"],
    ...stops.flatMap(([zoom, w]) => [zoom, ["case", highlighted, w * 2, w]]),
  ] as ExpressionSpecification;
}

const POI_COLORS: ExpressionSpecification = [
  "match",
  ["get", "kind"],
  "peak",
  "#6d4c41",
  "water",
  "#0277bd",
  "camp_site",
  "#2e7d32",
  "viewpoint",
  "#8e24aa",
  "pass",
  "#455a64",
  "#757575",
];

export function buildStyle(options: {
  basemapUrl: string;
  tilesUrl: string;
  filter: FilterSpecification | null;
}): StyleSpecification {
  const filter = options.filter ? { filter: options.filter } : {};
  const trailLines: LayerSpecification[] = [
    {
      id: "ht-trails-casing",
      type: "line",
      source: "trails",
      "source-layer": "trails",
      ...filter,
      layout: { "line-cap": "round", "line-join": "round" },
      paint: {
        "line-color": "#ffffff",
        "line-opacity": 0.9,
        "line-width": width([
          [8, 1.6],
          [12, 4],
          [16, 9],
        ]),
      },
    },
    {
      id: "ht-trails",
      type: "line",
      source: "trails",
      "source-layer": "trails",
      ...filter,
      layout: { "line-cap": "round", "line-join": "round" },
      paint: {
        "line-color": difficultyColor,
        "line-width": width([
          [8, 0.7],
          [12, 2],
          [16, 5],
        ]),
      },
    },
    {
      id: "ht-selected-casing",
      type: "line",
      source: "selected",
      layout: { "line-cap": "round", "line-join": "round" },
      paint: { "line-color": "#ffffff", "line-width": 9 },
    },
    {
      id: "ht-selected",
      type: "line",
      source: "selected",
      layout: { "line-cap": "round", "line-join": "round" },
      paint: { "line-color": "#ff6d00", "line-width": 5 },
    },
  ];

  const labels: LayerSpecification[] = [
    {
      id: "ht-pois",
      type: "circle",
      source: "trails",
      "source-layer": "pois",
      paint: {
        "circle-color": POI_COLORS,
        "circle-radius": ["interpolate", ["linear"], ["zoom"], 10, 3, 15, 6],
        "circle-stroke-color": "#ffffff",
        "circle-stroke-width": 1.5,
      },
    },
    {
      id: "ht-poi-labels",
      type: "symbol",
      source: "trails",
      "source-layer": "pois",
      minzoom: 11,
      filter: ["has", "name"],
      layout: {
        "text-field": [
          "case",
          ["all", ["in", ["get", "kind"], ["literal", ["peak", "pass"]]], ["has", "ele"]],
          ["concat", ["get", "name"], "\n", ["get", "ele"], " m"],
          ["get", "name"],
        ],
        "text-font": ["Noto Sans Regular"],
        "text-size": 11,
        "text-anchor": "top",
        "text-offset": [0, 0.6],
        "text-optional": true,
      },
      paint: { "text-color": POI_COLORS, "text-halo-color": "#ffffff", "text-halo-width": 1.5 },
    },
    {
      id: "ht-trail-labels",
      type: "symbol",
      source: "trails",
      "source-layer": "trails",
      minzoom: 12,
      ...filter,
      layout: {
        "symbol-placement": "line",
        "text-field": ["get", "name"],
        "text-font": ["Noto Sans Medium"],
        "text-size": 12,
      },
      paint: { "text-color": "#263238", "text-halo-color": "#ffffff", "text-halo-width": 1.5 },
    },
    {
      id: "ht-place",
      type: "circle",
      source: "place",
      paint: {
        "circle-color": "rgba(0, 0, 0, 0)",
        "circle-radius": 12,
        "circle-stroke-color": "#ff6d00",
        "circle-stroke-width": 3,
      },
    },
    {
      id: "ht-hover-point",
      type: "circle",
      source: "hover-point",
      paint: {
        "circle-color": "#ff6d00",
        "circle-radius": 6,
        "circle-stroke-color": "#ffffff",
        "circle-stroke-width": 2,
      },
    },
  ];

  // Trails go under the basemap's place names; our own labels go on top of everything.
  const basemap = basemapLayers("protomaps", namedFlavor("light"), { lang: "en" });
  const firstLabel = basemap.findIndex((layer) => layer.type === "symbol");
  const split = firstLabel === -1 ? basemap.length : firstLabel;

  return {
    version: 8,
    glyphs: "https://protomaps.github.io/basemaps-assets/fonts/{fontstack}/{range}.pbf",
    sprite: "https://protomaps.github.io/basemaps-assets/sprites/v4/light",
    sources: {
      protomaps: {
        type: "vector",
        url: `pmtiles://${options.basemapUrl}`,
        attribution: `<a href="https://protomaps.com">Protomaps</a> © <a href="${OSM_COPYRIGHT}">OpenStreetMap</a>`,
      },
      trails: {
        type: "vector",
        tiles: [options.tilesUrl],
        minzoom: TRAILS_MIN_ZOOM,
        maxzoom: 14,
        // OpenStreetMap is credited with the basemap; the full notices are in the side panel.
        attribution: `Elevation <a href="#credits">Copernicus</a>`,
      },
      selected: { type: "geojson", data: EMPTY },
      "hover-point": { type: "geojson", data: EMPTY },
      place: { type: "geojson", data: EMPTY },
    },
    layers: [...basemap.slice(0, split), ...trailLines, ...basemap.slice(split), ...labels],
  };
}
