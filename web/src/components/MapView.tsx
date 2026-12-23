import "maplibre-gl/dist/maplibre-gl.css";

import {
  addProtocol,
  type GeoJSONSource,
  GeolocateControl,
  Map as MapLibreMap,
  NavigationControl,
  type Point,
  ScaleControl,
  setWorkerUrl,
} from "maplibre-gl";
import workerUrl from "maplibre-gl/dist/maplibre-gl-worker.mjs?url";
import { Protocol } from "pmtiles";
import { useEffect, useRef, useState } from "react";

import { tilesUrl } from "../api";
import { absoluteUrl, BASEMAP_URL, PLACES_MIN_ZOOM, TRAILS_MIN_ZOOM } from "../config";
import { type Filters, mapFilter } from "../filters";
import { contains, inset } from "../geometry";
import { HASH_NAME, initialView } from "../mapHash";
import { buildStyle, PLACE_LAYERS, TRAIL_LAYERS } from "../mapStyle";
import { placeKey } from "../placeKey";
import type { Bbox, LngLat, TrailDetail } from "../types";

let setUp = false;
function setUpMapLibre() {
  if (setUp) return;
  // MapLibre finds its worker relative to its own file, which bundlers move. Import the worker
  // as a URL instead, so Vite serves it in development and copies it into the build.
  setWorkerUrl(workerUrl);
  addProtocol("pmtiles", new Protocol().tile);
  setUp = true;
}

/** Places are small dots, so a click this many pixels away still counts. */
const PLACE_TOLERANCE = 6;

const EMPTY: GeoJSON.FeatureCollection = { type: "FeatureCollection", features: [] };

export interface MapViewProps {
  filters: Filters;
  selected: TrailDetail | null;
  /** Trail to emphasise, e.g. while the pointer is over it in the list */
  highlightedId: number | null;
  /** Position to mark, e.g. while the pointer is over the elevation chart */
  hoverPoint: LngLat | null;
  /** The open place, to mark. The map moves to it if it isn't showing it already. */
  place: { lon: number; lat: number } | null;
  /** Zoom in on the place even if it is already in view, as when it was picked from the search */
  zoomToPlace: boolean;
  onMove: (bbox: Bbox) => void;
  onSelect: (id: number) => void;
  /** A place was clicked; see placeKey.ts for its key */
  onSelectPlace: (key: string) => void;
}

function viewBounds(map: MapLibreMap): Bbox {
  const b = map.getBounds();
  return [b.getWest(), b.getSouth(), b.getEast(), b.getNorth()];
}

/** Key of the place at a point on the screen, or else of one just beside it */
function placeAt(map: MapLibreMap, { x, y }: { x: number; y: number }): string | null {
  const t = PLACE_TOLERANCE;
  const around: [[number, number], [number, number]] = [
    [x - t, y - t],
    [x + t, y + t],
  ];
  for (const area of [[x, y] as [number, number], around]) {
    for (const feature of map.queryRenderedFeatures(area, { layers: PLACE_LAYERS })) {
      const key = placeKey(feature.properties);
      if (key) return key;
    }
  }
  return null;
}

export function MapView({
  filters,
  selected,
  highlightedId,
  hoverPoint,
  place,
  zoomToPlace,
  onMove,
  onSelect,
  onSelectPlace,
}: MapViewProps) {
  const container = useRef<HTMLDivElement>(null);
  const mapRef = useRef<MapLibreMap | null>(null);
  const [ready, setReady] = useState(false);
  const [view] = useState(initialView);
  const [zoom, setZoom] = useState(view.zoom);

  // Event handlers read the latest props through refs, so the map is created only once.
  const callbacks = useRef({ onMove, onSelect, onSelectPlace });
  callbacks.current = { onMove, onSelect, onSelectPlace };
  const initialFilter = useRef(mapFilter(filters));

  useEffect(() => {
    setUpMapLibre();
    const map = new MapLibreMap({
      container: container.current!,
      style: buildStyle({
        basemapUrl: absoluteUrl(BASEMAP_URL),
        tilesUrl: tilesUrl(),
        filter: initialFilter.current,
      }),
      center: view.center,
      zoom: view.zoom,
      hash: HASH_NAME,
      attributionControl: { compact: true },
    });
    mapRef.current = map;
    map.addControl(new NavigationControl(), "top-right");
    map.addControl(new GeolocateControl({ trackUserLocation: true }), "top-right");
    map.addControl(new ScaleControl(), "bottom-left");

    let hovered: string | number | undefined;
    const setHover = (id: string | number | undefined) => {
      if (hovered !== undefined) {
        map.setFeatureState(
          { source: "trails", sourceLayer: "trails", id: hovered },
          { highlight: false },
        );
      }
      hovered = id;
      if (id !== undefined) {
        map.setFeatureState({ source: "trails", sourceLayer: "trails", id }, { highlight: true });
      }
    };

    // Places are drawn over trails, so they come first under the pointer too.
    const trailAt = (point: Point) =>
      map.queryRenderedFeatures(point, { layers: ["ht-trails"] })[0]?.id;

    // As soon as the layers exist. "load" would also wait for every tile in view, so on a slow
    // connection or computer the map would ignore clicks and searches until they had all arrived.
    map.once("style.load", () => {
      setReady(true);
      callbacks.current.onMove(viewBounds(map));

      map.on("mousemove", ({ point }) => {
        const overPlace = placeAt(map, point) !== null;
        const trail = overPlace ? undefined : trailAt(point);
        map.getCanvas().style.cursor = overPlace || trail !== undefined ? "pointer" : "";
        setHover(trail);
      });
      map.on("mouseout", () => setHover(undefined));
      map.on("click", ({ point }) => {
        const key = placeAt(map, point);
        if (key) {
          callbacks.current.onSelectPlace(key);
          return;
        }
        const trail = trailAt(point);
        if (trail !== undefined) callbacks.current.onSelect(Number(trail));
      });
    });
    map.on("moveend", () => {
      setZoom(map.getZoom());
      callbacks.current.onMove(viewBounds(map));
    });

    return () => {
      map.remove();
      mapRef.current = null;
    };
  }, [view]);

  useEffect(() => {
    const map = mapRef.current;
    if (!map || !ready) return;
    const filter = mapFilter(filters);
    for (const layer of TRAIL_LAYERS) map.setFilter(layer, filter);
  }, [filters, ready]);

  useEffect(() => {
    const map = mapRef.current;
    if (!map || !ready) return;
    const source = map.getSource<GeoJSONSource>("selected");
    source?.setData(
      selected ? { type: "Feature", geometry: selected.geometry, properties: {} } : EMPTY,
    );
    // Bring the trail into view, unless it is already comfortably inside it.
    if (selected && !contains(inset(viewBounds(map), 0.1), selected.bbox)) {
      const [w, s, e, n] = selected.bbox;
      map.fitBounds(
        [
          [w, s],
          [e, n],
        ],
        { padding: 60, maxZoom: 15 },
      );
    }
  }, [selected, ready]);

  useEffect(() => {
    const map = mapRef.current;
    if (!map || !ready) return;
    map
      .getSource<GeoJSONSource>("hover-point")
      ?.setData(hoverPoint ? { type: "Point", coordinates: hoverPoint } : EMPTY);
  }, [hoverPoint, ready]);

  // By coordinates, as the same place arrives first from the search and then with its details
  const { lon, lat } = place ?? {};
  useEffect(() => {
    const map = mapRef.current;
    if (!map || !ready) return;
    const point: LngLat | null = lon === undefined || lat === undefined ? null : [lon, lat];
    map
      .getSource<GeoJSONSource>("place")
      ?.setData(point ? { type: "Point", coordinates: point } : EMPTY);
    if (!point) return;
    // A place clicked on the map is already in view, but one from a shared link may not be.
    const visible =
      map.getZoom() >= PLACES_MIN_ZOOM && contains(viewBounds(map), [...point, ...point]);
    if (zoomToPlace || !visible) {
      // Close enough to see the trails around it
      map.flyTo({ center: point, zoom: Math.max(map.getZoom(), 13) });
    }
  }, [lon, lat, zoomToPlace, ready]);

  useEffect(() => {
    const map = mapRef.current;
    if (!map || !ready || highlightedId === null) return;
    const feature = { source: "trails", sourceLayer: "trails", id: highlightedId };
    map.setFeatureState(feature, { highlight: true });
    return () => {
      if (map.getSource("trails")) map.setFeatureState(feature, { highlight: false });
    };
  }, [highlightedId, ready]);

  return (
    <div className="map">
      <div ref={container} className="map-canvas" />
      {zoom < TRAILS_MIN_ZOOM && <div className="map-hint">Zoom in to see trails</div>}
    </div>
  );
}
