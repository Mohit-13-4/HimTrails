-- Short descriptions of places, from Wikipedia, filled by `himtrails-descriptions`.
-- Unlike the trail tables, this one is kept when trail data is reloaded: it is linked to places by
-- OpenStreetMap id, and a place that has gone from the data simply has nothing to join to.
CREATE TABLE IF NOT EXISTS place_descriptions (
    osm_type      text NOT NULL,
    osm_id        bigint NOT NULL,
    wikidata      text,                -- Wikidata item of the article, such as Q633415
    title         text NOT NULL,       -- English Wikipedia article the text comes from
    url           text NOT NULL,
    text          text NOT NULL,       -- the article's opening, under CC BY-SA 4.0
    retrieved_at  timestamptz NOT NULL,
    PRIMARY KEY (osm_type, osm_id)
);
