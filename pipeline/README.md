# Pipeline

Downloads trails from OpenStreetMap, splits them into a graph of segments and loads them into PostGIS.
It covers all of Himachal Pradesh.

## Run it

You need Python 3.11+ and the database from the [main README](../README.md). Run these from the
repository root.

PowerShell:

```powershell
python -m venv pipeline/.venv
pipeline/.venv/Scripts/Activate.ps1
pip install -e "pipeline[dev]"
himtrails-pipeline himachal
```

On Linux or macOS, activate with `source pipeline/.venv/bin/activate` instead.

The first run downloads a 226 MB OpenStreetMap file and about 430 MB of elevation tiles to `data/raw/`.
After that, a load takes a few minutes, mostly spent reading those files.

| Area | Source |
| --- | --- |
| `himachal` | Geofabrik's Northern Zone file, clipped to the state boundary |
| `shimla`, `jakhu` | Overpass API; small areas for quick experiments, without hiking routes |

| Option | Effect |
| --- | --- |
| `--dry-run` | Print the summary without writing to the database |
| `--refresh` | Download the OpenStreetMap data again instead of using the copy in `data/raw/` |
| `--no-elevation` | Skip elevation, e.g. when offline; elevation columns are left empty |

Each load **replaces** all trail data in the database, in one transaction. If it fails, the previous
data stays.

The connection uses the same `POSTGRES_*` variables and defaults as `docker-compose.yml`, or
`DATABASE_URL` if set. The pipeline reads these from the environment, not from the `.env` file.

## How it works

1. **Download** (`geofabrik.py`, or `osm.py` for small areas): gets `highway` = `path`, `track`, `footway`,
   `steps` or `bridleway`, plus peaks, passes, water sources, campsites and viewpoints. Trails that cross the
   area's edge are kept whole. Geofabrik data also includes named hiking routes.
2. **Split** (`graph.py`): cuts each way at every node shared with another trail, or where it meets
   itself. Computes length in metres (horizontal distance) and a bounding box per segment.
3. **Elevation** (`dem.py`, `elevation.py`): samples the Copernicus GLO-30 model about every 30 m
   along each trail, then computes ascent, descent, the steepest stretch and a difficulty rating. See
   the [API guide](../api/README.md#elevation-and-difficulty) for how these are defined.
4. **Load** (`db.py`, `schema.sql`): rebuilds the tables below.

| Table | Contents |
| --- | --- |
| `ways` | One row per OSM way: geometry, length, elevation profile and figures, difficulty, OSM tags |
| `segments` | Graph edges: geometry, length, bounding box, start and end node |
| `nodes` | Graph nodes: trail ends and intersections |
| `routes` | Named hiking routes, with their full geometry including road sections |
| `route_ways` | Which ways each route follows; roads are left out, as they aren't in `ways` |
| `pois` | Peaks, passes (`mountain_pass=yes` or `natural=saddle`), water sources, campsites and viewpoints |
| `imports` | History of loads: area, OSM data time, segment count |
| `place_descriptions` | Descriptions from Wikipedia (see below). Kept across loads, as another step fills it |

## Place descriptions

The web app shows a short description of a place, such as a peak or pass, when Wikipedia has an article
about it. To fetch them, after loading the trails:

```
himtrails-descriptions
```

This takes about a minute. It asks [Wikidata](https://www.wikidata.org/) for everything in and around
the state that has an English Wikipedia article, then decides which article, if any, describes each of
our places:

1. **OpenStreetMap's link,** if the place has a `wikipedia=en:...` or `wikidata=Q...` tag.
2. **Otherwise, the same name nearby.** The article must be about the same kind of thing (a peak about a
   mountain, a pass about a mountain pass), with the same name within 12 km or a similar spelling within
   3 km. Spellings vary, so Chansal is Chanshal and Kunzum La is Kunzum Pass.
3. **Or a related place with the same name,** within 3 km: a peak can take the article about the pass
   named after it, as Chansal Peak takes Chanshal Pass, which "sits atop Chanshal Peak".

Articles about towns, villages, temples or constituencies are never used, nor peaks with a different
number (Chau Chau Kang Nilda II is not Chau Chau Kang Nilda). It then stores the first paragraph of each
article, with its link, in `place_descriptions`. Wikipedia text is under
[CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/), so the app shows where it came from.

Downloads are kept in `data/raw/wikipedia/`, and runs after the first reuse them.

| Option | Effect |
| --- | --- |
| `--list` | Also list each place and the article it got |
| `--dry-run` | Print the summary without writing to the database |
| `--refresh` | Download again, to pick up changes to Wikipedia or Wikidata |

A place gets no description when its article has the wrong coordinates on Wikidata: correcting them
there, or adding a `wikidata` tag to the place in OpenStreetMap, fixes it at the next run.

## Basemap

The web app draws its background map from a single file, `web/public/basemap/himachal.pmtiles`. To make
it, with the same environment active:

```
himtrails-basemap
```

This cuts Himachal Pradesh out of [Protomaps](https://protomaps.com/)' daily map of the world, which is
built from OpenStreetMap. It downloads only the parts it needs: a 79 MB file, with detail up to zoom 14.

It uses Protomaps' `pmtiles` tool, which it downloads on the first run to `data/raw/tools/`. The version
is fixed, and the download is checked against a known SHA-256 before it runs.

| Option | Effect |
| --- | --- |
| `--build 20261221.pmtiles` | Use that day's world map instead of the newest |
| `--maxzoom 15` | More detail, from 10 to 15 (default 14). Zoom 15 makes a file of about 140 MB |
| `--output path` | Write somewhere else |

The file is gitignored. Make it again to update the map.

## Results

See [docs/DATA_REPORT.md](../docs/DATA_REPORT.md) for what we got for Himachal Pradesh and what is missing.

## Tests

```
pytest pipeline
ruff check pipeline
```

Tests never use the network. Database tests run in a temporary schema, so loaded data is safe, and are
skipped if PostGIS isn't running. They use `data/sample/jakhu.json`, a small real extract of Jakhu Hill.
