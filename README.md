# HimTrails (working name)

A free, open-source app for discovering, navigating and recording trails, starting with
Himachal Pradesh, India. No paywalled features, and only openly licensed data.

> **Status: early development.** It runs locally: a data pipeline loads the trails, named hiking
> routes and elevation of all of Himachal Pradesh, an API serves them, and a web map lets you search
> and explore them. Track recording and offline maps are next; see the [roadmap](#roadmap).

![The web map around Manali, with trails coloured by difficulty](docs/images/map.jpg)

## What you can do

- Browse every trail mapped in OpenStreetMap across Himachal Pradesh, coloured by difficulty, with
  peaks, passes, water sources, campsites and viewpoints
- Search for a trail, or for a pass, peak or campsite to see the trails around it
- Click a peak, pass or other place to see what it is, with a short description from Wikipedia when
  there is an article about it
- Filter by difficulty, type, length and ascent
- Open a trail for its length, ascent, highest point and steepest stretch, an elevation chart and a
  GPX file for your GPS or phone
- Share a link to a trail, a place or a map view

<p>
  <img src="docs/images/trail.jpg" alt="Trail page for the Hamta Pass trek, with its elevation chart" width="66%">
  <img src="docs/images/phone.jpg" alt="The same trail page on a phone" width="30%">
</p>

![Chansal peak opened from the map, with its description from Wikipedia](docs/images/place.jpg)

## How it works

```mermaid
flowchart LR
    OSM[OpenStreetMap] --> P[Pipeline<br/>Python]
    DEM[Elevation model] --> P
    WIKI[Wikipedia] --> P
    P --> DB[(PostgreSQL<br/>+ PostGIS)]
    DB --> API[API<br/>FastAPI]
    API --> WEB[Web app<br/>React + MapLibre]
    TILES[PMTiles basemap] --> WEB
```

| Folder | Contents |
| --- | --- |
| [`pipeline/`](pipeline/) | Downloads and cleans OSM data, builds the trail graph, loads PostGIS |
| [`api/`](api/) | FastAPI service for trail search, details, GPX and map tiles |
| [`web/`](web/) | React + TypeScript + MapLibre web map |
| [`data/`](data/) | Local data, gitignored except for small samples |
| [`docs/`](docs/) | Data sources, data report and design decisions |

## Getting started

You need [Git](https://git-scm.com/) and [Docker](https://www.docker.com/) with Compose v2.
The commands below work in both PowerShell and Bash.

```
git clone https://github.com/Mohit-13-4/HimTrails.git
cd HimTrails
docker compose up -d --wait
```

Check that PostGIS is available:

```
docker compose exec db psql -U himtrails -d himtrails -c "SELECT postgis_full_version();"
```

The defaults work as they are. To change them, create a `.env` file in the project root (it is
gitignored):

| Variable | Default |
| --- | --- |
| `POSTGRES_USER` | `himtrails` |
| `POSTGRES_PASSWORD` | `himtrails` |
| `POSTGRES_DB` | `himtrails` |
| `POSTGRES_PORT` (on your machine) | `5433` |

Useful commands:

| Task | Command |
| --- | --- |
| Stop the database, keep its data | `docker compose down` |
| Stop it and **delete all its data** | `docker compose down -v` |

The user, password and database name only apply when the database is first created. To change them
later, delete the data and start again.

### Load the data and open the map

With the database running, Python 3.11+ and Node.js 22.12+ installed:

1. Follow the [pipeline guide](pipeline/README.md) to load the trails of Himachal Pradesh, fetch the
   place descriptions and make the basemap. The [data report](docs/DATA_REPORT.md) shows what you get.
2. Follow the [API guide](api/README.md) to serve them, with interactive docs at `/docs`.
3. Follow the [web app guide](web/README.md) to start the map at <http://localhost:5173>.

## Roadmap

- [x] **Phase 0:** repository structure and local PostGIS
- [x] **Phase 1:** OSM data pipeline for Himachal Pradesh
- [x] **Phase 2:** API with search, filters, elevation profiles and GPX export
- [x] **Phase 3:** web map with search, filters, trail pages and elevation charts
- [ ] **Phase 4:** track recording and GPX import/export
- [ ] **Phase 5:** installable PWA with offline maps
- [ ] **Phase 6:** routing, difficulty model, popularity heatmap, wrong-turn alerts

[PLAN.md](PLAN.md) has the details.

## Data and licences

The code is released under the [MIT License](LICENSE). Data keeps its own licence: trail data
comes from © [OpenStreetMap](https://www.openstreetmap.org/copyright) contributors under the ODbL,
the basemap is from [Protomaps](https://protomaps.com/), place descriptions are excerpts from
[Wikipedia](https://en.wikipedia.org/) under CC BY-SA 4.0, and elevation is produced using Copernicus
WorldDEM-30 (© DLR e.V. 2010-2014 and © Airbus Defence and Space GmbH 2014-2018, provided under
COPERNICUS by the European Union and ESA; all rights reserved).
See [docs/DATA_SOURCES.md](docs/DATA_SOURCES.md).

## Safety

OpenStreetMap coverage in Himachal Pradesh is patchy, and mapped trails may be inaccurate, closed or
dangerous. Don't rely on this project as your only means of navigation in the mountains.
