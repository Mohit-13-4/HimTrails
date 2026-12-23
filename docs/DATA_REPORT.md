# Data report: Himachal Pradesh

What the pipeline found in OpenStreetMap data exported on 17 December 2026, and what is missing.

## What we got

| Measure | Value |
| --- | --- |
| Ways | 9,737 (4,543 paths, 3,544 tracks, 1,250 footways, 369 steps, 31 bridleways) |
| Segments | 13,280 |
| Total length | 7,837 km (paths 4,381 km, tracks 3,188 km) |
| Intersections | 3,901 |
| Points of interest | 862 peaks, 348 passes, 575 water sources, 563 campsites, 172 viewpoints |

Ways are not hikes: one trek is often made of many ways, and many tracks are farm or forest roads.
Named hiking routes are closer to what people mean by a trek.

### Hiking routes

There are 316 named routes, with a median length of 7.9 km. They include Hampta Pass (25.1 km),
Indrahar Pass (25.5 km), Sar Pass (33.2 km) and Barsheni to Mud (79.4 km).

Things to know when using them:

- **Lengths are of the mapped line.** A path walked out and back is counted once, so the walking
  distance can be longer.
- **Routes are kept whole,** even when most of one lies outside the state. The longest, Trans Jammu
  Traverse (275.8 km), is an example.
- **Two are incomplete,** because parts lie outside the source file: Sankri to Chitkul, and Doni to
  Dhandarwari. They have `complete = false`.
- **Three follow only roads:** Singhar Jot, Langza to Hikkim and Ghora Pas.
- **Not imported:** two routes without a name, and routes made only of other routes, such as the Great
  Himalayan Trail India.

### Elevation

Every trail has an elevation profile. They range from 252 m to 6,092 m above sea level, and
difficulty ratings come out as follows:

| Difficulty | Trails | Average length | Average ascent |
| --- | ---: | ---: | ---: |
| Easy | 6,608 | 353 m | 33 m |
| Moderate | 1,629 | 1.0 km | 148 m |
| Hard | 1,341 | 1.7 km | 278 m |
| Very hard | 159 | 10.1 km | 1,396 m |

Most trails are short pieces of a longer walk, so most are rated easy on their own.

Checks against known heights:

| Place | Highest point on its trails | Published height |
| --- | ---: | ---: |
| Hampta Pass | 4,295 m | about 4,270 m |
| Indrahar Pass | 4,339 m | about 4,342 m |
| Kareri Lake | 2,945 m | about 2,934 m |

For the 307 mapped peaks with a surveyed `ele` tag, the model's height at the peak is a median of 26 m
off (84% within 100 m), and usually lower, since a 30 m pixel rarely sits exactly on a summit.

GLO-30 is a *surface* model: in forests and towns it gives the height of treetops and roofs rather than
the ground. The 5 m threshold for counting ascent filters out much of that noise, but gain figures in
forest are still somewhat high, and the steepest-stretch figure can be too.

## Gaps

### Most trails have no name

Only 1,007 ways (10%) have a name of their own. Hiking routes add a name for another 858, bringing it to
1,865 (19%). The same trek may also appear as several routes, such as three to Bhrigu Lake.

Names that exist often differ from what a trek is called. Routes and their trails are usually named
after their ends, so the Pin Parvati Pass trek is the route "Barsheni to Mud", and its trails have names
such as "Parvati Base Camp to Shepherd Camp". Passes are often named in a local language: "Jot", "La",
"Ghati" and "Gali" all mean pass. Searching places as well as trails helps (see
[decision 20](DECISIONS.md#20-search-matches-words-and-finds-places-too)); the lasting fix is better names
in OpenStreetMap, such as an `alt_name` on the route.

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

### Few places have a description

| Kind | Named | Described |
| --- | ---: | ---: |
| Peaks | 531 | 24 |
| Passes | 274 | 16 |
| Viewpoints | 77 | 4 |
| Campsites | 330 | 0 |
| Water sources | 89 | 0 |

The 44 descriptions, fetched on 23 December 2026, come from 33 English Wikipedia articles, so several
places share one. Three of the articles are a single line, such as "Mulkila is a mountain in India."

- **Most places have no article.** The area has 142 articles about mountains, passes, lakes and springs,
  and some of those are outside the state.
- **Hampta Pass has an article but gets no description,** because Wikidata and Wikipedia put it about
  35 km from where it is.
- **Sources can disagree.** OpenStreetMap gives Chansal peak a height of 4,020 m, and Wikipedia 4,520 m.

### Trails are poorly connected

The trails form 4,002 separate networks, because many meet only by road. Including roads would leave
341. Routing (Phase 6) will need roads.

## How this was checked

- Inside the Shimla test area, the Geofabrik and Overpass results are identical: the same 188 ways with
  the same nodes, and the same points of interest.
- The boundary used encloses 55,685 km²; the state's official area is 55,673 km².
- Segment and route lengths calculated by the pipeline and by PostGIS agree, and every stored
  geometry is valid.

The pipeline prints the main totals on each run. The district and road figures came from a
one-off analysis.
