# Data sources

Only openly licensed data is allowed. Add each source here before using it, and check its current
licence and attribution terms at that point.

## In use

| Source | Use | Licence | Attribution |
| --- | --- | --- | --- |
| [OpenStreetMap](https://www.openstreetmap.org/copyright), via [Geofabrik](https://download.geofabrik.de/asia/india/northern-zone.html) and the [Overpass API](https://overpass-api.de/) | Trails, hiking routes and points of interest | ODbL 1.0 | "© OpenStreetMap contributors", linked to the copyright page and visible on the map |
| [Copernicus DEM GLO-30](https://registry.opendata.aws/copernicus-dem/), from the AWS open data bucket | Elevation profiles, gain and loss, steepness | Free licence for the public ([terms](https://dataspace.copernicus.eu/explore-data/data-collections/copernicus-contributing-missions/collections-description/COP-DEM)) | For derived data: "produced using Copernicus WorldDEM-30 © DLR e.V. 2010-2014 and © Airbus Defence and Space GmbH 2014-2018 provided under COPERNICUS by the European Union and ESA; all rights reserved" |
| [Protomaps](https://protomaps.com/) daily basemap build, cut to Himachal Pradesh | Background map | ODbL 1.0 for the OpenStreetMap data; it also uses [Natural Earth](https://www.naturalearthdata.com/), which is public domain | "Protomaps © OpenStreetMap", visible on the map |
| [Protomaps basemap assets](https://github.com/protomaps/basemaps-assets) | Map fonts and icons, loaded from Protomaps' GitHub Pages | Fonts: Noto Sans, SIL Open Font License. Icons: derived from [tangrams/icons](https://github.com/tangrams/icons), MIT | None asked for while we load their copies; if we host them ourselves, keep their licence files with them |
| [Wikipedia](https://en.wikipedia.org/), in English | Descriptions of places: the first paragraph of the article | [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/) | With each description: that it is an excerpt, the article's title linked to the article, and the licence linked. Also in the side panel's credits |
| [Wikidata](https://www.wikidata.org/) | Finding the article about a place, by location, type and name | [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/) | None needed |

`data/sample/jakhu.json` is an unmodified Overpass extract of Jakhu Hill, Shimla, from 18 December 2026.
It is © OpenStreetMap contributors and available under the ODbL, not this repository's MIT licence.

The basemap file is made by `himtrails-basemap` (see the [pipeline guide](../pipeline/README.md#basemap)) and
is gitignored. The web app's code libraries (MapLibre GL JS, pmtiles and Protomaps' map style) are
BSD-3-Clause.

We only publish values derived from the elevation tiles, never the tiles themselves, which stay in the
gitignored `data/raw/dem/`. The attribution above comes from the Copernicus licence page linked in the
table. The full licence document could not be downloaded when this was written (December 2026); read it
before any commercial use.

## Share-alike

The ODbL has share-alike terms: if we publish a database derived from OpenStreetMap, it must also be
offered under the ODbL. The MIT licence covers this repository's code, not the data.

Wikipedia's CC BY-SA 4.0 also has share-alike terms: the descriptions, even shortened, stay under that
licence. This covers the text only, not the code or the other data shown beside it.
