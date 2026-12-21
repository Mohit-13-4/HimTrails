-- Trail graph tables. Geometry is WGS84 longitude/latitude (EPSG:4326).
-- Table names are unqualified so tests can create them in their own schema.

-- Each load replaces all trail data, so the tables are rebuilt rather than migrated.
-- Only the import history is kept.
-- The tables are named with their schema, so a table of the same name further along the search
-- path (such as the real data, while tests run in their own schema) is never dropped.
DO $$
BEGIN
    EXECUTE format(
        'DROP TABLE IF EXISTS %1$I.route_ways, %1$I.routes, %1$I.segments, %1$I.nodes,'
        ' %1$I.pois, %1$I.ways CASCADE',
        current_schema()
    );
END
$$;

CREATE TABLE IF NOT EXISTS imports (
    id          integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    area        text NOT NULL,
    osm_time    timestamptz NOT NULL,
    loaded_at   timestamptz NOT NULL DEFAULT now(),
    segments    integer NOT NULL
);

CREATE TABLE ways (
    id          bigint PRIMARY KEY,  -- OpenStreetMap way id
    highway     text NOT NULL,
    name        text,
    surface     text,
    sac_scale   text,
    access      text,
    tags        jsonb NOT NULL,
    length_m    double precision NOT NULL CHECK (length_m >= 0),
    -- Elevation, from the Copernicus DEM. NULL when the pipeline ran without it.
    gain_m      double precision,
    loss_m      double precision,
    min_ele_m   double precision,
    max_ele_m   double precision,
    max_grade_pct double precision,  -- steepest stretch of at least 200 m
    difficulty  smallint CHECK (difficulty BETWEEN 1 AND 4),  -- easy, moderate, hard, very hard
    profile     jsonb,               -- [[distance_m, elevation_m], ...] about every 30 m
    min_lon     double precision NOT NULL,
    min_lat     double precision NOT NULL,
    max_lon     double precision NOT NULL,
    max_lat     double precision NOT NULL,
    geom        geometry(LineString, 4326) NOT NULL
);

CREATE TABLE nodes (
    id          bigint PRIMARY KEY,  -- OpenStreetMap node id
    degree      integer NOT NULL,    -- segment ends meeting here
    geom        geometry(Point, 4326) NOT NULL
);

CREATE TABLE segments (
    way_id      bigint NOT NULL REFERENCES ways,
    seq         integer NOT NULL,
    from_node   bigint NOT NULL REFERENCES nodes,
    to_node     bigint NOT NULL REFERENCES nodes,
    length_m    double precision NOT NULL CHECK (length_m >= 0),
    min_lon     double precision NOT NULL,
    min_lat     double precision NOT NULL,
    max_lon     double precision NOT NULL,
    max_lat     double precision NOT NULL,
    geom        geometry(LineString, 4326) NOT NULL,
    PRIMARY KEY (way_id, seq)
);

CREATE TABLE pois (
    osm_type    text NOT NULL,
    osm_id      bigint NOT NULL,
    kind        text NOT NULL,
    name        text,
    tags        jsonb NOT NULL,
    geom        geometry(Point, 4326) NOT NULL,
    PRIMARY KEY (osm_type, osm_id)
);

-- Named hiking routes. The geometry is complete in itself: it includes road sections and parts
-- outside the state, which are not in the ways table.
CREATE TABLE routes (
    id          bigint PRIMARY KEY,  -- OpenStreetMap relation id
    name        text NOT NULL,
    length_m    double precision NOT NULL CHECK (length_m >= 0),  -- each way counted once
    complete    boolean NOT NULL,    -- false if parts are missing from the source file
    min_lon     double precision NOT NULL,
    min_lat     double precision NOT NULL,
    max_lon     double precision NOT NULL,
    max_lat     double precision NOT NULL,
    tags        jsonb NOT NULL,
    geom        geometry(MultiLineString, 4326) NOT NULL
);

-- Which trails each route follows
CREATE TABLE route_ways (
    route_id    bigint NOT NULL REFERENCES routes,
    way_id      bigint NOT NULL REFERENCES ways,
    PRIMARY KEY (route_id, way_id)
);

CREATE INDEX routes_geom_idx ON routes USING gist (geom);
CREATE INDEX route_ways_way_id_idx ON route_ways (way_id);
CREATE INDEX ways_geom_idx ON ways USING gist (geom);
CREATE INDEX nodes_geom_idx ON nodes USING gist (geom);
CREATE INDEX segments_geom_idx ON segments USING gist (geom);
CREATE INDEX segments_from_node_idx ON segments (from_node);
CREATE INDEX segments_to_node_idx ON segments (to_node);
CREATE INDEX pois_geom_idx ON pois USING gist (geom);
