# Pipeline

Downloads trails from OpenStreetMap, splits them into a graph of segments and loads them into PostGIS.
It covers the Shimla test area so far; all of Himachal Pradesh is next.

## Run it

You need Python 3.11+ and the database from the [main README](../README.md). Run these from the
repository root.

PowerShell:

```powershell
python -m venv pipeline/.venv
pipeline/.venv/Scripts/Activate.ps1
pip install -e "pipeline[dev]"
himtrails-pipeline shimla
```

On Linux or macOS, activate with `source pipeline/.venv/bin/activate` instead.

| Option | Effect |
| --- | --- |
| `--dry-run` | Print the summary without writing to the database |
| `--refresh` | Download again instead of using the copy in `data/raw/` |

Each load **replaces** all trail data in the database, in one transaction. If it fails, the previous
data stays.

The connection uses the same `POSTGRES_*` variables and defaults as `docker-compose.yml`, or
`DATABASE_URL` if set. The pipeline reads these from the environment, not from the `.env` file.

## How it works

1. **Download** (`osm.py`): asks the Overpass API for `highway` = `path`, `track`, `footway`, `steps`
   or `bridleway`, plus peaks, water sources, campsites and viewpoints. Retries if the server is busy.
2. **Split** (`graph.py`): cuts each way at every node shared with another trail, or where it meets
   itself. Computes length in metres (horizontal distance) and a bounding box per segment.
3. **Load** (`db.py`, `schema.sql`): writes the tables below.

| Table | Contents |
| --- | --- |
| `ways` | One row per OSM way, with `surface`, `sac_scale`, `access` and all other tags |
| `segments` | Graph edges: geometry, length, bounding box, start and end node |
| `nodes` | Graph nodes: trail ends and intersections |
| `pois` | Peaks, water sources, campsites and viewpoints |
| `imports` | History of loads: area, OSM data time, segment count |

## Shimla results

From OpenStreetMap data of 18 December 2026:

| Measure | Value |
| --- | --- |
| Ways | 188 (113 tracks, 37 footways, 28 steps, 9 paths, 1 bridleway) |
| Segments | 225 |
| Total length | 69.7 km |
| Points of interest | 8 peaks, 6 viewpoints, 5 water sources, no campsites |

Known gaps:

- **Trails are poorly connected:** they form 133 separate networks, because most join up by road and
  roads are not imported. Including roads would leave 10. Routing will need them.
- **Few names:** only 5 ways have one, and those are mostly town footways rather than hikes.
- **No difficulty ratings:** no way has `sac_scale`; 114 of 188 have `surface`.

## Tests

```
pytest pipeline
ruff check pipeline
```

Tests never use the network. Database tests run in a temporary schema, so loaded data is safe, and are
skipped if PostGIS isn't running. They use `data/sample/jakhu.json`, a small real extract of Jakhu Hill.
