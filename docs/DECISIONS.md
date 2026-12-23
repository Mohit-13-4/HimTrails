# Design decisions

Short notes on choices that aren't obvious from the code. Newest last.

## 1. One repository for the pipeline, API and web app

The parts share a data model and change together, and a single repository is easier to run and review.

## 2. Pinned PostGIS image, bound to localhost

`docker-compose.yml` pins PostgreSQL 17 with PostGIS 3.5 rather than using `latest`, because a
PostgreSQL major upgrade can't read an existing data volume. The port is only published on
`127.0.0.1`, since the default credentials are public.

## 3. Overpass API for the test area

Overpass returns just the Shimla data in one request, with no large file to clip. It is not
used for the whole state; see decision 7.

## 4. Trails are split only where they share an OSM node

Lines that cross on the map without a shared node are not connected on the ground as far as
OpenStreetMap knows (a bridge, for example), so splitting there would invent junctions.

## 5. Roads are left out for now

Phase 1 imports trails only, which leaves the graph fragmented (133 networks around Shimla, or 10 with
roads). That is fine for showing and searching trails, but routing in Phase 6 will need roads too.

## 6. Each load replaces everything (see also decision 13)

Reloading from scratch in one transaction is simpler than merging changes, and handles ways deleted or
re-split in OpenStreetMap. The cost is that only one area can be loaded at a time.

## 7. Geofabrik for the whole state

The public Overpass server is often full and asks automated users to go elsewhere. Geofabrik publishes
a daily file with a checksum. It has none for Himachal Pradesh alone, so we download its Northern Zone
file (226 MB) and clip it to the state boundary found in the same file. Reading it needs `osmium`.

## 8. Hiking routes carry their own geometry

OpenStreetMap stores a trek such as Hampta Pass as a relation grouping many ways. About 14% of those
ways in our routes are roads, which we don't import as trails (decision 5). Building routes only from
the `ways` table would leave holes, so each route stores its full shape, and `route_ways` links it to
the trails it follows.

## 9. Elevation from Copernicus GLO-30, read with rasterio

GLO-30 is free, has 30 m resolution and is in an open AWS bucket that needs no account. We read it with
rasterio, the standard Python raster library. It is a heavy dependency, as it bundles GDAL, but it
handles the file format and coordinates reliably. Each trail is sampled about every 30 m, at the nearest
pixel; interpolating between pixels would add little at this resolution.

## 10. Ascent ignores changes under 5 m

Adding up every small rise would count the model's noise as climbing and inflate the total. Changes are
counted only once they reach 5 m from the last counted point. The final stretch to the trail's end is
always counted in full, so a steady climb is never cut short.

## 11. Difficulty v1 is a few transparent rules

Length plus ascent (Naismith's rule), raised by steep ground, altitude over 4,000 m and OSM's
`sac_scale`. Rules are easy to explain and check; a model trained on real GPS tracks is planned for
Phase 6. The rules are listed in the [API guide](../api/README.md#elevation-and-difficulty).

## 12. Every OSM way is a trail in the API

`/trails` lists all 9,737 ways, and each lists the named routes it belongs to. This keeps every mapped
path findable, including on the map. The cost is that most results are unnamed fragments, so search
screens should use `named=true`.

## 13. Each load rebuilds the tables

Because every load replaces all the data, the pipeline drops and recreates its tables instead of
migrating them. The drop names the current schema explicitly, so tests running in their own schema
can't drop the real tables further along the search path. Only the `imports` history is kept.

## 14. Trails reach the map as vector tiles from PostGIS

At state scale the 9,737 trails are too much to send as one GeoJSON file, and a pre-built tile file
would need rebuilding after every load. The API builds each tile on request with `ST_AsMVT`, so the
map always matches the database. Trails appear from zoom 8, where one tile covers about 150 km;
points of interest from zoom 10. A cold tile can take seconds on a slow disk, and browsers may cache
tiles for an hour. For offline use (Phase 5) we may render them into a PMTiles file instead.

## 15. A Protomaps basemap, cut to Himachal at zoom 14

Protomaps publishes a daily OpenStreetMap basemap of the world as one PMTiles file, and its tool can
cut out a region without downloading the rest. Himachal up to zoom 14 is 79 MB; zoom 15 nearly
doubles that for little gain, as MapLibre enlarges zoom 14 tiles well. The file is gitignored and
made by `himtrails-basemap`, which pins the tool's version and checks the download's SHA-256 before
running it, because it is a program fetched from the internet.

## 16. Fonts and icons are loaded from Protomaps for now

The map style loads its fonts and icons from Protomaps' GitHub Pages, which is free and needs no
setup. It means the map needs a connection for labels; Phase 5 (offline) will host them with the app.

## 17. The map and the list share one set of filters

Filters become both an API query for the list and a MapLibre filter on the tiles' fields, so the map
hides the same trails as the list without loading new tiles. Without a search, the list shows trails
in view, sorted by name so named trails come first, and includes unnamed ones because the map does too
(decision 12). A search covers the whole state (decision 20).

## 18. The open trail and map position live in the URL

The open trail is `?trail=<id>`, added with the browser's history so the back button closes it. The
map position is MapLibre's `#map=zoom/lat/lon`. The app reads that hash itself before creating the
map, because MapLibre clears it when a map is removed, which React does once on start-up in
development.

## 19. The elevation chart is plain SVG

One small chart doesn't justify adding a charting library to the download. The chart is an SVG path
with a pointer readout, about a hundred lines, and is easy to test.

## 20. Search matches words, and finds places too

Testing showed that searching "pin parvati pass trek" found nothing, though the trek is mapped: its
route is "Barsheni to Mud", and only the pass carries the name. So:

- Each word must appear in a name, in any order, and filler words such as "trek" are ignored. Words
  match parts of names (`ILIKE`); a search takes about 25 ms over 10,000 trails, with no search
  engine needed.
- Passes are imported as points of interest, and `/places` searches them with peaks, campsites,
  viewpoints and water sources. Choosing a place moves the map there, so the list shows its trails.
  Words like "pass" or "jot" also match a place's kind, because OSM often uses local words for pass.
- A search covers the whole state, not just the map view, as people search for treks they can't see.

There is no spelling tolerance yet ("Hampta" and "Hamta" are different words). PostgreSQL's `pg_trgm`
could add it if needed.

## 21. JIT compilation is off for the API

PostgreSQL compiles a query to machine code (JIT) when it expects the query to be expensive. It
overestimated a three-word search, which then spent 334 ms compiling and a few running, twice per
request. The API's queries are all short, so its connections turn JIT off; the busiest zoom 8 map
tile also went from about 110 ms to 70 ms. Route lookups in `/trails` are written as `id IN (...)`, which
PostgreSQL estimates correctly, so they would stay fast even with JIT on.

## 22. Place descriptions come from Wikipedia, fetched ahead of time

People want to know what a peak or pass is when they click it. Travel and trekking sites aren't openly
licensed, so descriptions come from Wikipedia, and places without an article show none.

- **Fetched by the pipeline, not on each click.** Clicks stay fast, the app doesn't depend on Wikipedia
  being up, a run sends only a few requests, and descriptions can work offline later. The cost is that
  edits to Wikipedia appear only after running `himtrails-descriptions --refresh`.
- **Matched by type and distance as well as name.** Names alone gave wrong matches: "Chamba Jot", a pass,
  took the article about Chamba town. A wrong description is worse than none, so the rules are strict,
  and an article about a town or village is never used.
- **A peak and a pass with the same name can share an article,** if within 3 km. The article's title is
  always shown, so it is clear what the text is about.
- **Kept in a table of their own,** which reloading the trails doesn't clear.
