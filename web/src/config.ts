export const API_URL = (import.meta.env.VITE_API_URL ?? "/api").replace(/\/$/, "");
export const BASEMAP_URL = import.meta.env.VITE_BASEMAP_URL ?? "/basemap/himachal.pmtiles";

/** The map needs absolute URLs, as tiles are fetched from a web worker. */
export function absoluteUrl(path: string): string {
  return new URL(path, window.location.href).href;
}

/** Kullu and Kangra, where most trails are mapped. */
export const INITIAL_VIEW = { center: [77.0, 32.05] as [number, number], zoom: 8.3 };

/** The API sends trails in map tiles from this zoom level (see TRAILS_MIN_ZOOM in the API). */
export const TRAILS_MIN_ZOOM = 8;
/** Places such as peaks appear in the tiles from this zoom level (POIS_MIN_ZOOM in the API). */
export const PLACES_MIN_ZOOM = 10;

export const OSM_COPYRIGHT = "https://www.openstreetmap.org/copyright";
export const DEM_NOTICE =
  "Elevation produced using Copernicus WorldDEM-30 © DLR e.V. 2010-2014 and © Airbus Defence " +
  "and Space GmbH 2014-2018 provided under COPERNICUS by the European Union and ESA; all rights " +
  "reserved.";
