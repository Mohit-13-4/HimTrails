# Web app

A map of the trails of Himachal Pradesh, built with React, TypeScript and MapLibre GL JS. You can:

- browse every mapped trail on a basemap, coloured by difficulty, with peaks, passes, water
  sources, campsites and viewpoints
- search the whole state for trails and places; pick a pass, peak or campsite to see the trails
  around it, which helps when a trek's trails are named after other places
- filter by difficulty, type, length and ascent; the map and the list always apply the same filters
- open a trail to see its length, ascent, highest point and steepest stretch, an elevation chart
  that follows your pointer on the map, and a GPX download
- share a link: the open trail (`?trail=`) and the map position (`#map=`) are kept in the URL, and the
  back button works

![Trail page for the Hamta Pass trek](../docs/images/trail.jpg)

## Run it

You need [Node.js](https://nodejs.org/) 22.12 or later, and the [API](../api/README.md) running on
port 8000 with data loaded. Run these from the repository root; they work in PowerShell and Bash.

1. Make the basemap, a 79 MB file cut from Protomaps' map of the world. This only needs doing once,
   with the pipeline's Python environment active (see the [pipeline guide](../pipeline/README.md#basemap)):

   ```
   himtrails-basemap
   ```

2. Install and start the app:

   ```
   cd web
   npm install
   npm run dev
   ```

3. Open <http://localhost:5173>.

In development, Vite sends requests for `/api/...` to the API at `http://127.0.0.1:8000`, so the
browser sees a single site.

| Command | What it does |
| --- | --- |
| `npm run dev` | Start the development server with live reload |
| `npm test` | Run the tests once |
| `npm run typecheck` | Check types |
| `npm run build` | Check types and build the site into `dist/` |
| `npm run preview` | Serve `dist/` locally, with the same `/api` forwarding |
| `npx prettier --write .` | Format the code |

## Configuration

Set these in the environment, or in `web/.env.local` (gitignored), when building:

| Variable | Default | Meaning |
| --- | --- | --- |
| `VITE_API_URL` | `/api` | Where the API is. The API accepts requests from any site. |
| `VITE_BASEMAP_URL` | `/basemap/himachal.pmtiles` | Where the basemap file is. It must support HTTP range requests, as most static hosts do. |

`npm run build` copies the basemap into `dist/` with the rest of the site.

## How it works

The map has three kinds of data:

| Data | From | Notes |
| --- | --- | --- |
| Basemap | `public/basemap/himachal.pmtiles`, read with the [pmtiles](https://github.com/protomaps/PMTiles) library | Styled with Protomaps' `light` theme; fonts and icons come from Protomaps' hosted copies for now |
| Trails and points of interest | The API's vector tiles, `/tiles/{z}/{x}/{y}.mvt` | Trails from zoom 8, points of interest from zoom 10 |
| The list, places and trail pages | `/trails`, `/places`, `/places/{osm_type}/{osm_id}` and `/trails/{id}` | The list shows the trails in view, or with a search, matching trails anywhere; 20 at a time |

The filters become both an API query for the list and a MapLibre filter on the trail tiles, so the
map hides the same trails as the list without loading new tiles.

Clicking a place on the map, or picking one from the search, opens it above the list. The open trail and
place are in the URL (`?trail=123`, `?place=node-456`), so they can be shared and the back button works.

| File | Contents |
| --- | --- |
| `src/App.tsx` | Page layout and state: filters, the list, the open trail and place |
| `src/useSelection.ts`, `src/placeKey.ts` | The open trail and place, kept in the URL |
| `src/components/MapView.tsx` | The map: layers, hover and click, zooming to the open trail |
| `src/mapStyle.ts` | Map style: basemap, trail colours by difficulty, highlights |
| `src/filters.ts` | Filters, as an API query and as a map filter |
| `src/components/ElevationChart.tsx` | Elevation chart, drawn as SVG |
| `src/components/PlaceList.tsx` | Places matching the search |
| `src/components/PlaceDetails.tsx` | The open place, with its description and credit |
| `src/components/` | The other parts of the side panel |
| `src/api.ts` | API calls and error messages |
| `src/format.ts`, `src/geometry.ts` | Number formatting and distance along a trail |

## Tests

```
cd web
npm test
```

Tests use [Vitest](https://vitest.dev/) and [Testing Library](https://testing-library.com/) and need no
API: they replace it, and the map, with stand-ins. On Windows, the first run can take a while if antivirus
software scans the test runner's files.

## Attribution

The map always shows "© OpenStreetMap" and credits Protomaps and Copernicus elevation, and the side
panel has the full notices. A place's description is shown with the article's title and link and its
license. Keep them visible in any change; see
[docs/DATA_SOURCES.md](../docs/DATA_SOURCES.md).
