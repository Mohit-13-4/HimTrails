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

The first run downloads a 226 MB file to `data/raw/`; after that, a load takes about a minute.

| Area | Source |
| --- | --- |
| `himachal` | Geofabrik's Northern Zone file, clipped to the state boundary |
| `shimla`, `jakhu` | Overpass API; small areas for quick experiments, without hiking routes |

| Option | Effect |
| --- | --- |
| `--dry-run` | Print the summary without writing to the database |
| `--refresh` | Download again instead of using the copy in `data/raw/` |

Each load **replaces** all trail data in the database, in one transaction. If it fails, the previous
data stays.

The connection uses the same `POSTGRES_*` variables and defaults as `docker-compose.yml`, or
`DATABASE_URL` if set. The pipeline reads these from the environment, not from the `.env` file.

## How it works

1. **Download** (`geofabrik.py`, or `osm.py` for small areas): gets `highway` = `path`, `track`, `footway`,
   `steps` or `bridleway`, plus peaks, water sources, campsites and viewpoints. Trails that cross the
   area's edge are kept whole. Geofabrik data also includes named hiking routes.
2. **Split** (`graph.py`): cuts each way at every node shared with another trail, or where it meets
   itself. Computes length in metres (horizontal distance) and a bounding box per segment.
3. **Load** (`db.py`, `schema.sql`): writes the tables below.

| Table | Contents |
| --- | --- |
| `ways` | One row per OSM way, with `surface`, `sac_scale`, `access` and all other tags |
| `segments` | Graph edges: geometry, length, bounding box, start and end node |
| `nodes` | Graph nodes: trail ends and intersections |
| `routes` | Named hiking routes, with their full geometry including road sections |
| `route_ways` | Which ways each route follows; roads are left out, as they aren't in `ways` |
| `pois` | Peaks, water sources, campsites and viewpoints |
| `imports` | History of loads: area, OSM data time, segment count |

## Results

See [docs/DATA_REPORT.md](../docs/DATA_REPORT.md) for what we got for Himachal Pradesh and what is missing.

## Tests

```
pytest pipeline
ruff check pipeline
```

Tests never use the network. Database tests run in a temporary schema, so loaded data is safe, and are
skipped if PostGIS isn't running. They use `data/sample/jakhu.json`, a small real extract of Jakhu Hill.
