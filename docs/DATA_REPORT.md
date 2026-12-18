# Data report: Himachal Pradesh

What the pipeline found in OpenStreetMap data exported on 17 December 2026, and what is missing.

## What we got

| Measure | Value |
| --- | --- |
| Ways | 9,737 (4,543 paths, 3,544 tracks, 1,250 footways, 369 steps, 31 bridleways) |
| Segments | 13,280 |
| Total length | 7,837 km (paths 4,381 km, tracks 3,188 km) |
| Intersections | 3,901 |
| Points of interest | 862 peaks, 575 water sources, 563 campsites, 172 viewpoints |

These are mapped ways, not hikes: one trek is often made of many ways, and many tracks are farm or
forest roads.

## Gaps

### Trek names are stored somewhere we don't read yet

Only 1,007 ways (10%) have a name. OpenStreetMap often keeps a trek's name on a *route relation* that
groups its ways. At least 315 hiking or foot routes use trails in our data, including Hampta Pass,
Indrahar Pass, Sar Pass and Kinnaur Kailash. They cover 1,568 ways, 858 of which have no name of their
own. Importing them is the most useful next improvement to the data.

### Coverage is very uneven

| District | Ways | Named | Length (km) | km per 100 km² |
| --- | ---: | ---: | ---: | ---: |
| Kullu | 2,512 | 432 | 2,044 | 37.2 |
| Shimla | 1,147 | 14 | 1,109 | 21.6 |
| Lahaul and Spiti | 533 | 90 | 856 | 6.2 |
| Chamba | 740 | 185 | 802 | 12.3 |
| Mandi | 971 | 37 | 800 | 20.2 |
| Kangra | 2,020 | 226 | 718 | 12.5 |
| Sirmaur | 392 | 8 | 467 | 16.5 |
| Kinnaur | 214 | 6 | 416 | 6.5 |
| Solan | 388 | 5 | 239 | 12.3 |
| Una | 674 | 0 | 202 | 13.1 |
| Bilaspur | 67 | 0 | 58 | 5.0 |
| Hamirpur | 54 | 1 | 18 | 1.6 |

Each way is counted in the district containing its middle node. Another 25 ways (109 km)
matched no district; some trails cross the state boundary.

Kullu has a quarter of the total length. Kinnaur and Lahaul and Spiti are thinly mapped for such
important trekking areas, though much of their land is high and uninhabited.

### Little information about the trails

- **Difficulty:** 465 ways (5%) have a `sac_scale` rating.
- **Surface:** 1,741 ways (18%) have a `surface`.
- **Access:** 64 ways have an `access` tag. No tag does not mean a trail is open: permits and seasonal
  closures are mostly not recorded.

### Trails are poorly connected

The trails form 4,002 separate networks, because many meet only by road. Including roads would leave
341. Routing (Phase 6) will need roads.

## How this was checked

- Inside the Shimla test area, the Geofabrik and Overpass results are identical: the same 188 ways with
  the same nodes, and the same points of interest.
- The boundary used encloses 55,685 km²; the state's official area is 55,673 km².
- Segment lengths calculated by the pipeline and by PostGIS give the same total, and every stored
  geometry is valid.

The pipeline prints the main totals on each run. The district, route and road figures came from a
one-off analysis.
