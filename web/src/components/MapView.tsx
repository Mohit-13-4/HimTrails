import "maplibre-gl/dist/maplibre-gl.css";

import {
  addProtocol,
  type GeoJSONSource,
  GeolocateControl,
  Map as MapLibreMap,
  NavigationControl,
  ScaleControl,
  setWorkerUrl,
} from "maplibre-gl";
import workerUrl from "maplibre-gl/dist/maplibre-gl-worker.mjs?url";
import { Protocol } from "pmtiles";
import { useEffect, useRef, useState } from "react";

import { tilesUrl } from "../api";
import { absoluteUrl, BASEMAP_URL, TRAILS_MIN_ZOOM } from "../config";
import { type Filters, mapFilter } from "../filters";
import { contains, inset } from "../geometry";
import { HASH_NAME, initialView } from "../mapHash";
import { buildStyle, TRAIL_LAYERS } from "../mapStyle";
import type { Bbox, LngLat, Place, TrailDetail } from "../types";

let setUp = false;
function setUpMapLibre() {
  if (setUp) return;
  // MapLibre finds its worker relative to its own file, which bundlers move. Import the worker
  // as a URL instead, so Vite serves it in development and copies it into the build.
  setWorkerUrl(workerUrl);
  addProtocol("pmtiles", new Protocol().tile);
  setUp = true;
}

const EMPTY: GeoJSON.FeatureCollection = { type: "FeatureCollection", features: [] };

export interface MapViewProps {
  filters: Filters;
  selected: TrailDetail | null;
  /** Trail to emphasise, e.g. while the pointer is over it in the list */
  highlightedId: number | null;
  /** Position to mark, e.g. while the pointer is over the elevation chart */
  hoverPoint: LngLat | null;
  /** Place chosen from the search, to show and mark */
  place: Place | null;
  onMove: (bbox: Bbox) => void;
  onSelect: (id: number) => void;
}

function viewBounds(map: MapLibreMap): Bbox {
  const b = map.getBounds();
  return [b.getWest(), b.getSouth(), b.getEast(), b.getNorth()];
}

export function MapView({
  filters,
  selected,
  highlightedId,
  hoverPoint,
  place,
  onMove,
  onSelect,
}: MapViewProps) {
  const container = useRef<HTMLDivElement>(null);
  const mapRef = useRef<MapLibreMap | null>(null);
  const [ready, setReady] = useState(false);
  const [view] = useState(initialView);
  const [zoom, setZoom] = useState(view.zoom);

  // Event handlers read the latest props through refs, so the map is created only once.
  const callbacks = useRef({ onMove, onSelect });
  callbacks.current = { onMove, onSelect };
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

    map.on("load", () => {
      setReady(true);
      callbacks.current.onMove(viewBounds(map));
    });
    map.on("moveend", () => {
      setZoom(map.getZoom());
      callbacks.current.onMove(viewBounds(map));
    });
    map.on("mousemove", "ht-trails", (event) => {
      map.getCanvas().style.cursor = "pointer";
      setHover(event.features?.[0]?.id);
    });
    map.on("mouseleave", "ht-trails", () => {
      map.getCanvas().style.cursor = "";
      setHover(undefined);
    });
    map.on("click", "ht-trails", (event) => {
      const id = event.features?.[0]?.id;
      if (id !== undefined) callbacks.current.onSelect(Number(id));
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

  useEffect(() => {
    const map = mapRef.current;
    if (!map || !ready) return;
    const point: LngLat | null = place && [place.lon, place.lat];
    map
      .getSource<GeoJSONSource>("place")
      ?.setData(point ? { type: "Point", coordinates: point } : EMPTY);
    // Close enough to see the trails around it
    if (point) map.flyTo({ center: point, zoom: Math.max(map.getZoom(), 13) });
  }, [place, ready]);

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
