/// <reference types="vite/client" />

interface ImportMetaEnv {
  /** Base URL of the HimTrails API. Default: /api, proxied to the local API in development. */
  readonly VITE_API_URL?: string;
  /** URL of the basemap PMTiles file. Default: /basemap/himachal.pmtiles */
  readonly VITE_BASEMAP_URL?: string;
}

interface ImportMeta {
  readonly env: ImportMetaEnv;
}
