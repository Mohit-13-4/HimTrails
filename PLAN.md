# HimTrails: Build Plan (Phase 1: Himachal Pradesh)

## Honest scope note
Matching a mature app's features is realistic. Matching its curated trail data is not, because that is
years of human curation. Our plan: derive trails from OpenStreetMap, then layer our own verification
(your real treks, community GPX uploads). Himachal's OSM trail coverage is patchy, so the "verified
routes" layer is where this app can be genuinely better than the big apps.

## Phases

### Phase 0: Repo and setup (day 1)
- Create GitHub repo, add README, MIT license, .gitignore
- docker-compose with PostGIS
- Pick a real project name and logo (original, no resemblance to existing apps)

### Phase 1: Data pipeline (week 1)
- Download Himachal data (Geofabrik India extract clipped to the Himachal boundary, or Overpass by bbox)
- Extract paths: highway=path, track, footway, steps, bridleway; plus peaks, water, camping, viewpoints
- Split ways at intersections into segments (graph: nodes = intersections, edges = segments)
- Compute length, tags (surface, sac_scale, access), bounding box
- Load into PostGIS with spatial indexes
- Tests on a small sample area (e.g. Shimla)

### Phase 2: API (week 2)
- GET /trails (search, bbox, length, difficulty, elevation gain filters)
- GET /trails/{id} (geometry, stats, elevation profile, GPX export)
- Elevation: sample DEM along each trail; compute gain/loss
- Difficulty score v1: rule-based on distance, gain, steepness, sac_scale

### Phase 3: Web map app (weeks 3-4)
- MapLibre map with PMTiles basemap for Himachal
- Trail layer, search, filters, trail detail page with elevation chart
- Attribution for OSM visible on the map

### Phase 4: Recording and GPX (week 5)
- Record a track via browser geolocation, save locally, export GPX
- GPX import; overlay your own track on a trail

### Phase 5: Offline and PWA (week 6)
- Service worker, installable PWA, offline region download (PMTiles + trail JSON)
- This replaces the paid "offline maps" feature at zero cost

### Phase 6: Smart features (data science showcase)
- Routing on the segment graph (shortest, least steep)
- Difficulty model trained on real GPX tracks (ML)
- Popularity heatmap from uploaded tracks
- Wrong-turn alert (distance from route, on-device)
- Later: accounts, reviews, photos, native mobile app (React Native)

## Free hosting ideas
- Frontend + PMTiles: Cloudflare Pages / GitHub Pages
- API + DB: free tiers (Neon or Supabase for Postgres+PostGIS; Render or Fly.io for FastAPI)

## First build steps
Run these inside the project folder, one at a time.

1. "Read PLAN.md. Set up the repo structure, README, .gitignore, MIT license and a
   docker-compose.yml with PostGIS. Then commit."
2. "Build the Phase 1 pipeline for a small test area first (Shimla). Download OSM paths, split into
   segments with intersections, load into PostGIS, and write tests."
3. "Scale the pipeline to all of Himachal Pradesh and report how many trails/segments we got and
   what the data gaps are."

## Resume tips
- Commit small and often with clear messages
- Keep a good README with screenshots and an architecture diagram
- Add a "What I learned / design decisions" section in /docs
- Deploy a live demo link
