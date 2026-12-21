# Data sources

Only openly licensed data is allowed. Add each source here before using it, and check its current
licence and attribution terms at that point.

## In use

| Source | Use | Licence | Attribution |
| --- | --- | --- | --- |
| [OpenStreetMap](https://www.openstreetmap.org/copyright), via [Geofabrik](https://download.geofabrik.de/asia/india/northern-zone.html) and the [Overpass API](https://overpass-api.de/) | Trails, hiking routes and points of interest | ODbL 1.0 | "© OpenStreetMap contributors", linked to the copyright page and visible on the map |
| [Copernicus DEM GLO-30](https://registry.opendata.aws/copernicus-dem/), from the AWS open data bucket | Elevation profiles, gain and loss, steepness | Free licence for the public ([terms](https://dataspace.copernicus.eu/explore-data/data-collections/copernicus-contributing-missions/collections-description/COP-DEM)) | For derived data: "produced using Copernicus WorldDEM-30 © DLR e.V. 2010-2014 and © Airbus Defence and Space GmbH 2014-2018 provided under COPERNICUS by the European Union and ESA; all rights reserved" |

`data/sample/jakhu.json` is an unmodified Overpass extract of Jakhu Hill, Shimla, from 18 December 2026.
It is © OpenStreetMap contributors and available under the ODbL, not this repository's MIT licence.

## Planned

| Source | Use | Licence | Attribution |
| --- | --- | --- | --- |
| [Protomaps](https://protomaps.com/) basemap | Background map tiles | ODbL 1.0 (derived from OpenStreetMap) | As for OpenStreetMap, plus a Protomaps credit |

We only publish values derived from the elevation tiles, never the tiles themselves, which stay in the
gitignored `data/raw/dem/`. The attribution above comes from the Copernicus licence page linked in the
table. The full licence document could not be downloaded when this was written (December 2026); read it
before any commercial use.

## Share-alike

The ODbL has share-alike terms: if we publish a database derived from OpenStreetMap, it must also be
offered under the ODbL. The MIT licence covers this repository's code, not the data.
