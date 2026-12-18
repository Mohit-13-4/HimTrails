-- Trail graph tables. Geometry is WGS84 longitude/latitude (EPSG:4326).
-- Table names are unqualified so tests can create them in their own schema.

CREATE TABLE IF NOT EXISTS imports (
    id          integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    area        text NOT NULL,
    osm_time    timestamptz NOT NULL,
    loaded_at   timestamptz NOT NULL DEFAULT now(),
    segments    integer NOT NULL
);

CREATE TABLE IF NOT EXISTS ways (
    id          bigint PRIMARY KEY,  -- OpenStreetMap way id
    highway     text NOT NULL,
    name        text,
    surface     text,
    sac_scale   text,
    access      text,
    tags        jsonb NOT NULL
);

CREATE TABLE IF NOT EXISTS nodes (
    id          bigint PRIMARY KEY,  -- OpenStreetMap node id
    degree      integer NOT NULL,    -- segment ends meeting here
    geom        geometry(Point, 4326) NOT NULL
);

CREATE TABLE IF NOT EXISTS segments (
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

CREATE TABLE IF NOT EXISTS pois (
    osm_type    text NOT NULL,
    osm_id      bigint NOT NULL,
    kind        text NOT NULL,
    name        text,
    tags        jsonb NOT NULL,
    geom        geometry(Point, 4326) NOT NULL,
    PRIMARY KEY (osm_type, osm_id)
);

CREATE INDEX IF NOT EXISTS nodes_geom_idx ON nodes USING gist (geom);
CREATE INDEX IF NOT EXISTS segments_geom_idx ON segments USING gist (geom);
CREATE INDEX IF NOT EXISTS segments_from_node_idx ON segments (from_node);
CREATE INDEX IF NOT EXISTS segments_to_node_idx ON segments (to_node);
CREATE INDEX IF NOT EXISTS pois_geom_idx ON pois USING gist (geom);
