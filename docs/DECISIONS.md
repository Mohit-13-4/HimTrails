# Design decisions

Short notes on choices that aren't obvious from the code. Newest last.

## 1. One repository for the pipeline, API and web app

The parts share a data model and change together, and a single repository is easier to run and review.

## 2. Pinned PostGIS image, bound to localhost

`docker-compose.yml` pins PostgreSQL 17 with PostGIS 3.5 rather than using `latest`, because a
PostgreSQL major upgrade can't read an existing data volume. The port is only published on
`127.0.0.1`, since the default credentials are public.

## 3. Overpass API for the test area

Overpass returns just the Shimla data in one request, with no large file to clip. For the whole state
we'll compare it with a Geofabrik extract, since the public Overpass server is shared and often busy.

## 4. Trails are split only where they share an OSM node

Lines that cross on the map without a shared node are not connected on the ground as far as
OpenStreetMap knows (a bridge, for example), so splitting there would invent junctions.

## 5. Roads are left out for now

Phase 1 imports trails only, which leaves the graph fragmented (133 networks around Shimla, or 10 with
roads). That is fine for showing and searching trails, but routing in Phase 6 will need roads too.

## 6. Each load replaces everything

Reloading from scratch in one transaction is simpler than merging changes, and handles ways deleted or
re-split in OpenStreetMap. The cost is that only one area can be loaded at a time.
