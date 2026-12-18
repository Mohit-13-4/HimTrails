# Pipeline

Not implemented yet (Phase 1). It will:

1. Download OpenStreetMap data for the target area, starting with Shimla
2. Extract paths, plus peaks, water, campsites and viewpoints
3. Split paths at intersections into a graph of segments
4. Compute segment lengths and keep useful tags (`surface`, `sac_scale`, `access`)
5. Load the result into PostGIS

Planned stack: Python 3.11+, pyosmium or the Overpass API, GeoPandas, Shapely, pytest.
