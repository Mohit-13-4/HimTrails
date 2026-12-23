"""HimTrails API. Run with: uvicorn himtrails_api.main:app --reload"""

import json
import re
from typing import Annotated, Literal

from fastapi import Depends, FastAPI, HTTPException, Path, Query, Response
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import Connection, and_, case, false, func, literal_column, or_, select, text
from sqlalchemy.dialects.postgresql import distinct_on

from himtrails_api import gpx, search
from himtrails_api.db import (
    get_connection,
    imports,
    place_descriptions,
    pois,
    route_ways,
    routes,
    ways,
)
from himtrails_api.schemas import (
    DIFFICULTY_LEVELS,
    Description,
    Difficulty,
    Place,
    PlaceDetail,
    RouteRef,
    TrailDetail,
    TrailPage,
    TrailSummary,
)

OSM_ATTRIBUTION = "© OpenStreetMap contributors, ODbL (https://www.openstreetmap.org/copyright)"
DEM_ATTRIBUTION = (
    "Elevation produced using Copernicus WorldDEM-30 © DLR e.V. 2010-2014 and © Airbus Defence and"
    " Space GmbH 2014-2018 provided under COPERNICUS by the European Union and ESA;"
    " all rights reserved"
)
WIKIPEDIA_LICENSE = "CC BY-SA 4.0"
WIKIPEDIA_LICENSE_URL = "https://creativecommons.org/licenses/by-sa/4.0/"

app = FastAPI(
    title="HimTrails API",
    description="Search trails in Himachal Pradesh. Trail data " + OSM_ATTRIBUTION + ".",
    version="0.1.0",
)
# The API is public and read-only, so any website may call it.
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["GET"])

Db = Annotated[Connection, Depends(get_connection)]


def route_list():
    """Named routes using each way, as a JSON array ordered by name."""
    return (
        select(
            func.coalesce(
                func.jsonb_agg(func.jsonb_build_object("id", routes.c.id, "name", routes.c.name)),
                literal_column("'[]'::jsonb"),  # jsonb_agg gives NULL, not [], for no rows
            )
        )
        .select_from(route_ways.join(routes, routes.c.id == route_ways.c.route_id))
        .where(route_ways.c.way_id == ways.c.id)
        .scalar_subquery()
    )


SUMMARY_COLUMNS = [
    ways.c.id,
    ways.c.name,
    ways.c.highway,
    ways.c.length_m,
    ways.c.gain_m,
    ways.c.loss_m,
    ways.c.max_ele_m,
    ways.c.difficulty,
    ways.c.min_lon,
    ways.c.min_lat,
    ways.c.max_lon,
    ways.c.max_lat,
    route_list().label("routes"),
]


def metres(value: float | None) -> float | None:
    """Whole metres: the data isn't more accurate than that."""
    return None if value is None else round(value)


def summary_fields(row) -> dict:
    routes_used = sorted(row.routes, key=lambda r: r["name"])
    return {
        "id": row.id,
        "name": row.name,
        "highway": row.highway,
        "length_m": metres(row.length_m),
        "gain_m": metres(row.gain_m),
        "loss_m": metres(row.loss_m),
        "max_ele_m": metres(row.max_ele_m),
        "difficulty": DIFFICULTY_LEVELS.get(row.difficulty),
        "routes": [RouteRef(**r) for r in routes_used],
        "bbox": (row.min_lon, row.min_lat, row.max_lon, row.max_lat),
    }


def parse_bbox(value: str | None) -> tuple[float, float, float, float] | None:
    if value is None:
        return None
    try:
        min_lon, min_lat, max_lon, max_lat = (float(part) for part in value.split(","))
    except ValueError:
        message = "bbox must be four numbers: min_lon,min_lat,max_lon,max_lat"
        raise HTTPException(422, message) from None
    if not (-180 <= min_lon < max_lon <= 180 and -90 <= min_lat < max_lat <= 90):
        raise HTTPException(422, "bbox must have min < max, within -180..180 and -90..90")
    return min_lon, min_lat, max_lon, max_lat


SORTS = {
    "name": [ways.c.name.asc().nulls_last()],
    "length": [ways.c.length_m.asc()],
    "-length": [ways.c.length_m.desc()],
    "gain": [ways.c.gain_m.asc().nulls_last()],
    "-gain": [ways.c.gain_m.desc().nulls_last()],
}


@app.get("/", include_in_schema=False)
def root():
    return {"name": "HimTrails API", "docs": "/docs", "attribution": [OSM_ATTRIBUTION]}


@app.get("/health")
def health(db: Db):
    """Whether the API can reach the database, and which data it holds."""
    latest = db.execute(
        select(imports.c.area, imports.c.osm_time).order_by(imports.c.id.desc()).limit(1)
    ).first()
    return {
        "status": "ok",
        "area": latest.area if latest else None,
        "osm_data_from": latest.osm_time if latest else None,
    }


@app.get("/trails", response_model=TrailPage)
def list_trails(
    db: Db,
    q: Annotated[
        str | None,
        Query(
            min_length=2,
            description="Words from the trail's or a route's name, in any order. Words such as"
            " trek and trail are ignored.",
            examples=["hampta pass"],
        ),
    ] = None,
    bbox: Annotated[
        str | None,
        Query(description="min_lon,min_lat,max_lon,max_lat", examples=["77,32,77.3,32.4"]),
    ] = None,
    min_length_km: Annotated[float | None, Query(ge=0)] = None,
    max_length_km: Annotated[float | None, Query(ge=0)] = None,
    min_gain_m: Annotated[float | None, Query(ge=0)] = None,
    max_gain_m: Annotated[float | None, Query(ge=0)] = None,
    difficulty: Annotated[list[Difficulty] | None, Query()] = None,
    highway: Annotated[list[str] | None, Query(description="path, track, footway, ...")] = None,
    named: Annotated[
        bool | None, Query(description="Only trails with a name of their own or on a route")
    ] = None,
    sort: Annotated[str, Query(pattern="^(name|-?length|-?gain)$")] = "name",
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
):
    """Search and filter trails. Each trail is one OpenStreetMap way."""
    # Trails on a route, as a list worked out once rather than a lookup for each trail: PostgreSQL
    # expects the lookup to be slow and spends longer preparing it than running it.
    on_route = select(route_ways.c.way_id).join(routes, routes.c.id == route_ways.c.route_id)
    # Filter on the same whole metres the API returns, so a trail shown with a gain of 150 m
    # matches min_gain_m=150.
    length = func.round(ways.c.length_m)
    gain = func.round(ways.c.gain_m)
    conditions = []
    if q:
        # Every word must appear in the trail's name or in the name of a route it is part of.
        words = search.words(q)
        if not words:
            conditions.append(false())
        for word in words:
            pattern = search.like_pattern(word)
            conditions.append(
                or_(
                    ways.c.name.ilike(pattern, escape="\\"),
                    ways.c.id.in_(on_route.where(routes.c.name.ilike(pattern, escape="\\"))),
                )
            )
    if box := parse_bbox(bbox):
        conditions.append(ways.c.geom.intersects(func.ST_MakeEnvelope(*box, 4326)))
    if min_length_km is not None:
        conditions.append(length >= min_length_km * 1000)
    if max_length_km is not None:
        conditions.append(length <= max_length_km * 1000)
    if min_gain_m is not None:
        conditions.append(gain >= min_gain_m)
    if max_gain_m is not None:
        conditions.append(gain <= max_gain_m)
    if difficulty:
        levels = [level for level, label in DIFFICULTY_LEVELS.items() if label in difficulty]
        conditions.append(ways.c.difficulty.in_(levels))
    if highway:
        conditions.append(ways.c.highway.in_(highway))
    if named is not None:
        has_name = or_(ways.c.name.isnot(None), ways.c.id.in_(on_route))
        conditions.append(has_name if named else ~has_name)

    where = and_(True, *conditions)
    total = db.execute(select(func.count()).select_from(ways).where(where)).scalar_one()
    rows = db.execute(
        select(*SUMMARY_COLUMNS)
        .where(where)
        .order_by(*SORTS[sort], ways.c.id)
        .limit(limit)
        .offset(offset)
    ).all()
    items = [TrailSummary(**summary_fields(row)) for row in rows]
    return TrailPage(total=total, limit=limit, offset=offset, items=items)


# The order places are listed in, when several match
PLACE_KINDS = ["pass", "peak", "camp_site", "viewpoint", "water"]
NEARBY_DEGREES = 0.01  # about a kilometre: places with the same name closer than this are one


def elevation(value: str | None) -> int | None:
    """OpenStreetMap's ele tag in whole metres, if it is a plain number of metres."""
    match = re.fullmatch(r"\s*(\d+(?:\.\d+)?)\s*m?\s*", value or "")
    return round(float(match[1])) if match else None


PLACE_COLUMNS = [
    pois.c.osm_type,
    pois.c.osm_id,
    pois.c.kind,
    pois.c.name,
    pois.c.tags["ele"].astext.label("ele"),
    func.ST_X(pois.c.geom).label("lon"),
    func.ST_Y(pois.c.geom).label("lat"),
]


def place_fields(row) -> dict:
    """Fields of a Place, from a row with the PLACE_COLUMNS."""
    return {
        "osm_type": row.osm_type,
        "osm_id": row.osm_id,
        "kind": row.kind,
        "name": row.name,
        "ele_m": elevation(row.ele),
        "lon": round(row.lon, 5),
        "lat": round(row.lat, 5),
        "osm_url": f"https://www.openstreetmap.org/{row.osm_type}/{row.osm_id}",
    }


@app.get("/places", response_model=list[Place])
def search_places(
    db: Db,
    q: Annotated[
        str,
        Query(
            min_length=2,
            description="Words from the place's name, in any order. Words such as pass, la, jot,"
            " peak or camp also match the kind of place.",
            examples=["pin parvati pass"],
        ),
    ],
    limit: Annotated[int, Query(ge=1, le=20)] = 5,
):
    """Named passes, peaks, campsites, viewpoints and water sources, passes and peaks first.

    Many treks are known by the pass they cross, while OpenStreetMap names their trails after
    places along the way. Finding the pass shows where to look.
    """
    words = search.words(q)
    if not words:
        return []
    conditions = [pois.c.name.isnot(None)]
    for word in words:
        match = pois.c.name.ilike(search.like_pattern(word), escape="\\")
        if kind := search.KIND_WORDS.get(word):
            match = or_(match, pois.c.kind == kind)
        conditions.append(match)

    rank = case(
        {kind: i for i, kind in enumerate(PLACE_KINDS)}, value=pois.c.kind, else_=len(PLACE_KINDS)
    )
    matches = (
        select(
            *PLACE_COLUMNS,
            rank.label("rank"),
            # Groups places with the same name near each other, such as a pass also mapped as a
            # viewpoint, or a peak mapped twice.
            func.ST_ClusterDBSCAN(pois.c.geom, NEARBY_DEGREES, 1)
            .over(partition_by=func.lower(pois.c.name))
            .label("cluster"),
        )
        .where(*conditions)
        .subquery()
    )
    name = func.lower(matches.c.name)
    one_per_place = (
        select(matches)
        .ext(distinct_on(name, matches.c.cluster))
        .order_by(name, matches.c.cluster, matches.c.rank, matches.c.osm_id)
        .subquery()
    )
    rows = db.execute(
        select(one_per_place)
        .order_by(
            one_per_place.c.rank,
            func.length(one_per_place.c.name),  # shorter names match more closely
            one_per_place.c.name,
        )
        .limit(limit)
    ).all()
    return [Place(**place_fields(row)) for row in rows]


@app.get("/places/{osm_type}/{osm_id}", response_model=PlaceDetail)
def get_place(osm_type: Literal["node", "way", "relation"], osm_id: int, db: Db):
    """One place, with the opening of the Wikipedia article about it when there is one.

    Each place on the map tiles has its osm_type and osm_id, to look it up here.
    """
    described = and_(
        place_descriptions.c.osm_type == pois.c.osm_type,
        place_descriptions.c.osm_id == pois.c.osm_id,
    )
    row = db.execute(
        select(
            *PLACE_COLUMNS,
            place_descriptions.c.text,
            place_descriptions.c.title,
            place_descriptions.c.url,
            place_descriptions.c.retrieved_at,
        )
        .select_from(pois.outerjoin(place_descriptions, described))
        .where(pois.c.osm_type == osm_type, pois.c.osm_id == osm_id)
    ).first()
    if row is None:
        raise HTTPException(404, f"No place {osm_type}/{osm_id}")
    description = None
    if row.text:
        description = Description(
            text=row.text,
            title=row.title,
            url=row.url,
            license=WIKIPEDIA_LICENSE,
            license_url=WIKIPEDIA_LICENSE_URL,
            retrieved_at=row.retrieved_at,
        )
    attribution = [OSM_ATTRIBUTION]
    if description:
        attribution.append(
            f"Description from Wikipedia, {WIKIPEDIA_LICENSE} ({WIKIPEDIA_LICENSE_URL})"
        )
    return PlaceDetail(**place_fields(row), description=description, attribution=attribution)


def find_trail(db: Connection, trail_id: int, *columns):
    row = db.execute(select(*columns).where(ways.c.id == trail_id)).first()
    if row is None:
        raise HTTPException(404, f"No trail with id {trail_id}")
    return row


@app.get("/trails/{trail_id}", response_model=TrailDetail)
def get_trail(trail_id: int, db: Db):
    """Everything about one trail: geometry, elevation profile and OpenStreetMap tags."""
    row = find_trail(
        db,
        trail_id,
        *SUMMARY_COLUMNS,
        ways.c.surface,
        ways.c.sac_scale,
        ways.c.access,
        ways.c.min_ele_m,
        ways.c.max_grade_pct,
        ways.c.tags,
        ways.c.profile,
        func.ST_AsGeoJSON(ways.c.geom).label("geojson"),
    )
    attribution = [OSM_ATTRIBUTION] + ([DEM_ATTRIBUTION] if row.profile else [])
    return TrailDetail(
        **summary_fields(row),
        surface=row.surface,
        sac_scale=row.sac_scale,
        access=row.access,
        min_ele_m=metres(row.min_ele_m),
        max_grade_pct=None if row.max_grade_pct is None else round(row.max_grade_pct, 1),
        tags=row.tags,
        osm_url=f"https://www.openstreetmap.org/way/{trail_id}",
        geometry=json.loads(row.geojson),
        profile=row.profile,
        attribution=attribution,
    )


# Each vertex of the trail with its distance from the start along the line
VERTICES = text("""
    SELECT ST_X(point) AS lon, ST_Y(point) AS lat,
           coalesce(sum(step) OVER (ORDER BY n), 0) AS distance
    FROM (
        SELECT (d).path[1] AS n, (d).geom AS point,
               ST_Distance(lag((d).geom) OVER (ORDER BY (d).path[1])::geography,
                           (d).geom::geography) AS step
        FROM (SELECT ST_DumpPoints(geom) AS d FROM ways WHERE id = :id) AS dumped
    ) AS steps
    ORDER BY n
""")


@app.get(
    "/trails/{trail_id}/gpx",
    response_class=Response,
    responses={200: {"content": {"application/gpx+xml": {}}}},
)
def get_trail_gpx(trail_id: int, db: Db):
    """The trail as a GPX track, with elevations, for GPS devices and other apps."""
    row = find_trail(db, trail_id, ways.c.name, ways.c.profile, route_list().label("routes"))
    points = [tuple(p) for p in db.execute(VERTICES, {"id": trail_id}).all()]
    name = row.name or next((r["name"] for r in row.routes), None) or f"Trail {trail_id}"
    attribution = OSM_ATTRIBUTION + (f". {DEM_ATTRIBUTION}" if row.profile else "")
    body = gpx.build(
        name, f"https://www.openstreetmap.org/way/{trail_id}", points, row.profile, attribution
    )
    return Response(
        body,
        media_type="application/gpx+xml",
        headers={"Content-Disposition": f'attachment; filename="trail-{trail_id}.gpx"'},
    )


TRAILS_MIN_ZOOM = 8  # one tile is about 150 km wide; below this a tile would hold every trail
POIS_MIN_ZOOM = 10

# Mapbox Vector Tiles, built by PostGIS. Each trail carries the fields the map filters on, so it can
# show the same trails as the list. Features are clipped to the tile plus a small buffer.
TILE = text("""
    WITH bounds AS (
        SELECT ST_TileEnvelope(:z, :x, :y) AS tile,
               ST_Transform(ST_TileEnvelope(:z, :x, :y), 4326) AS box
    ),
    trails AS (
        SELECT w.id,
               coalesce(w.name, (SELECT min(r.name) FROM route_ways rw
                                 JOIN routes r ON r.id = rw.route_id
                                 WHERE rw.way_id = w.id)) AS name,
               w.highway, w.difficulty,
               round(w.length_m)::int AS length_m, round(w.gain_m)::int AS gain_m,
               ST_AsMVTGeom(ST_Transform(w.geom, 3857), bounds.tile, 4096, 64, true) AS geom
        FROM ways w, bounds
        WHERE :z >= :trails_min_zoom AND w.geom && bounds.box
    ),
    pois AS (
        SELECT p.osm_type, p.osm_id, p.kind, p.name, p.tags->>'ele' AS ele,
               ST_AsMVTGeom(ST_Transform(p.geom, 3857), bounds.tile, 4096, 64, true) AS geom
        FROM pois p, bounds
        WHERE :z >= :pois_min_zoom AND p.geom && bounds.box
    )
    SELECT (SELECT coalesce(ST_AsMVT(trails, 'trails', 4096, 'geom', 'id'), '')
            FROM trails WHERE geom IS NOT NULL)
        || (SELECT coalesce(ST_AsMVT(pois, 'pois', 4096, 'geom'), '')
            FROM pois WHERE geom IS NOT NULL)
""")


@app.get(
    "/tiles/{z}/{x}/{y}.mvt",
    response_class=Response,
    responses={200: {"content": {"application/vnd.mapbox-vector-tile": {}}}},
)
def get_tile(
    z: Annotated[int, Path(ge=0, le=22)],
    x: Annotated[int, Path(ge=0)],
    y: Annotated[int, Path(ge=0)],
    db: Db,
):
    """Map tile with a `trails` layer (from zoom 8) and a `pois` layer (from zoom 10).

    Trails have `name` (their own, or a route's), `highway`, `difficulty` (1 to 4), `length_m`
    and `gain_m`. Points of interest have `kind` (pass, peak, water, camp_site or viewpoint),
    `name` and `ele`.
    """
    if x >= 2**z or y >= 2**z:
        raise HTTPException(404, f"No tile {z}/{x}/{y}")
    tile = db.execute(
        TILE,
        {
            "z": z,
            "x": x,
            "y": y,
            "trails_min_zoom": TRAILS_MIN_ZOOM,
            "pois_min_zoom": POIS_MIN_ZOOM,
        },
    ).scalar_one()
    return Response(
        bytes(tile),
        media_type="application/vnd.mapbox-vector-tile",
        headers={"Cache-Control": "public, max-age=3600"},
    )
