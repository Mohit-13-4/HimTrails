# API

A read-only HTTP API for searching trails, built with FastAPI. Each trail is one OpenStreetMap way;
named hiking routes are listed on the trails they use.

## Run it

You need the database from the [main README](../README.md), with data loaded by the
[pipeline](../pipeline/README.md). Run these from the repository root.

PowerShell:

```powershell
python -m venv api/.venv
api/.venv/Scripts/Activate.ps1
pip install -e api
uvicorn himtrails_api.main:app --reload
```

On Linux or macOS, activate with `source api/.venv/bin/activate` instead.

Then open <http://127.0.0.1:8000/docs> for interactive documentation of every endpoint and parameter.
The API connects with the same `POSTGRES_*` variables or `DATABASE_URL` as the pipeline.

## Endpoints

| Endpoint | Returns |
| --- | --- |
| `GET /trails` | A page of trails matching the filters below |
| `GET /trails/{id}` | One trail with its geometry (GeoJSON), elevation profile and all OSM tags |
| `GET /trails/{id}/gpx` | The trail as a GPX track with elevations, for GPS devices and other apps |
| `GET /health` | Whether the database is reachable, and the date of its OpenStreetMap data |
| `GET /places` | Named passes, peaks, campsites, viewpoints and water sources matching a search |
| `GET /places/{osm_type}/{osm_id}` | One place, with a short description from Wikipedia if there is one |
| `GET /tiles/{z}/{x}/{y}.mvt` | Map tiles of trails and points of interest, for the web map |

Filters for `GET /trails`, all optional:

| Parameter | Meaning |
| --- | --- |
| `q` | Words from the trail's name or a route it belongs to, in any order, e.g. `hampta pass`. Each word must match, even partly; words such as `trek` and `trail` are ignored |
| `bbox` | Only trails crossing this box: `min_lon,min_lat,max_lon,max_lat` |
| `min_length_km`, `max_length_km` | Length of the trail |
| `min_gain_m`, `max_gain_m` | Total ascent |
| `difficulty` | `easy`, `moderate`, `hard` or `very_hard`; repeat it to allow several |
| `highway` | OSM type: `path`, `track`, `footway`, `steps` or `bridleway`; can be repeated |
| `named` | `true` for trails with a name of their own or on a named route |
| `sort` | `name` (default), `length`, `-length`, `gain` or `-gain` (`-` means largest first) |
| `limit`, `offset` | Paging: up to 100 trails per page |

For example, hard trails on named routes near Manali, longest first:

```
/trails?bbox=77.0,32.1,77.4,32.5&named=true&difficulty=hard&sort=-length
```

Most trails have no name of their own (see the [data report](../docs/DATA_REPORT.md)), so `named=true`
is a good default for search screens.

### Places

Many treks are known by the pass they cross, while OpenStreetMap names their trails after places
along the way. `GET /places?q=pin+parvati+pass+trek` finds the pass, and the trails around it can then
be listed with `bbox`.

Search words work as for trails. The words `pass`, `la`, `jot`, `ghati` and `gali` also match any pass,
`peak` any peak and `camp` any campsite, so `indrahar pass` finds Indrahar Jot. Results are passes
first, then peaks, campsites, viewpoints and water sources; places with the same name within about a
kilometre, such as a pass also mapped as a viewpoint, are listed once. `limit` is 5 by default, up
to 20.

`GET /places/node/6532596618` returns one place with a `description`: the opening of a Wikipedia article,
its title and link, and its license, CC BY-SA 4.0. Show the link and license wherever you show the text.
The article may be about a related place, such as the pass a peak is named after, so show its title too.
`description` is null when no article was found, which is the case for most places. The
[pipeline guide](../pipeline/README.md#place-descriptions) explains how articles are chosen.

## Elevation and difficulty

Elevation comes from the Copernicus GLO-30 model, sampled about every 30 m. `gain_m` and `loss_m`
ignore height changes under 5 m, which are mostly noise in the model. Elevation is `null` if the
pipeline ran with `--no-elevation`.

`difficulty` is a first, rule-based version:

1. **Effort:** length in km plus 1 km for every 100 m of ascent (as in Naismith's rule).
   Under 5 is easy, under 10 moderate, under 20 hard, and 20 or more very hard.
2. **Steepness** can raise it: a stretch of 200 m or more at 25% makes it at least moderate,
   and at 40% at least hard.
3. **Altitude:** reaching 4,000 m makes it at least hard, because of the risk of altitude sickness.
4. **OSM's `sac_scale`**, where mapped, sets a minimum: `mountain_hiking` moderate,
   `demanding_mountain_hiking` hard, any alpine grade very hard.

The rules can only raise a rating, never lower it.

## Map tiles

`/tiles/{z}/{x}/{y}.mvt` returns [vector tiles](https://github.com/mapbox/vector-tile-spec) made by PostGIS
from the loaded data, so the map always matches the database. Browsers may cache them for an hour.

| Layer | From zoom | Fields |
| --- | --- | --- |
| `trails` | 8 | Feature id = trail id; `name` (its own, or a route's), `highway`, `difficulty` (1 easy to 4 very hard), `length_m`, `gain_m` |
| `pois` | 10 | `osm_type` and `osm_id`, to look the place up; `kind` (`pass`, `peak`, `water`, `camp_site` or `viewpoint`), `name`, `ele` |

The trail fields are the ones the list filters use, so the web app can hide the same trails on the map.

## Tests

```
pip install -e pipeline -e "api[dev]"
pytest api
```

The tests load the Jakhu Hill sample into a temporary schema with made-up elevations, so they need
PostGIS running but never touch the loaded data.

## Attribution

Responses with elevation include the required Copernicus notice in `attribution`; GPX files carry it
in their description. Trail data is © OpenStreetMap contributors under the ODbL.
