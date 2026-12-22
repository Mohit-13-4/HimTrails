import json

import pytest
import requests

from himtrails_pipeline import osm

EMPTY = {"osm3s": {"timestamp_osm_base": "2026-01-01T00:00:00Z"}, "elements": []}


class FakeResponse:
    def __init__(self, status_code=200, body=None):
        self.status_code = status_code
        self.body = body

    def raise_for_status(self):
        if self.status_code >= 400:
            raise requests.HTTPError(str(self.status_code))

    def json(self):
        return self.body


@pytest.fixture
def overpass(monkeypatch):
    """Replace the network with a queue of replies; returns (replies, calls made)."""
    replies, calls = [], []

    def post(url, **kwargs):
        calls.append(kwargs["data"]["data"])
        reply = replies.pop(0)
        if isinstance(reply, Exception):
            raise reply
        return reply

    monkeypatch.setattr(osm.requests, "post", post)
    monkeypatch.setattr(osm.time, "sleep", lambda seconds: None)
    return replies, calls


def parse(*elements):
    return osm.parse({**EMPTY, "elements": list(elements)})


def test_query_has_bbox_and_every_trail_type():
    query = osm.build_query((31.0, 77.0, 31.1, 77.1))
    assert '"^(path|track|footway|steps|bridleway)$"](31.0,77.0,31.1,77.1)' in query


def test_query_asks_for_passes():
    query = osm.build_query((31.0, 77.0, 31.1, 77.1))
    assert 'nwr["mountain_pass"="yes"]' in query
    assert 'nwr["natural"="saddle"]' in query


@pytest.mark.parametrize(
    ("tags", "kind"),
    [
        ({"mountain_pass": "yes", "natural": "saddle"}, "pass"),
        ({"natural": "saddle", "name": "Indrahar Jot"}, "pass"),
        ({"mountain_pass": "yes", "tourism": "viewpoint"}, "pass"),
        ({"tourism": "viewpoint"}, "viewpoint"),
        ({"mountain_pass": "no"}, None),
        ({"highway": "path"}, None),
    ],
)
def test_poi_kind(tags, kind):
    assert osm.poi_kind(tags) == kind


def test_parse_separates_trails_nodes_and_pois():
    data = parse(
        {"type": "way", "id": 1, "nodes": [10, 11], "tags": {"highway": "path"}},
        {"type": "node", "id": 10, "lat": 31.0, "lon": 77.0},
        {"type": "node", "id": 11, "lat": 31.1, "lon": 77.1, "tags": {"natural": "peak"}},
        {
            "type": "way",
            "id": 2,
            "nodes": [20, 21, 20],
            "center": {"lat": 31.2, "lon": 77.2},
            "tags": {"tourism": "camp_site"},
        },
    )
    assert data.timestamp == "2026-01-01T00:00:00Z"
    assert data.nodes == {10: (77.0, 31.0), 11: (77.1, 31.1)}
    assert [way.id for way in data.ways] == [1]
    assert [(p.osm_type, p.osm_id, p.kind, p.coordinate) for p in data.pois] == [
        ("node", 11, "peak", (77.1, 31.1)),
        ("way", 2, "camp_site", (77.2, 31.2)),
    ]


def test_parse_keeps_one_copy_of_elements_returned_twice():
    peak = {"type": "node", "id": 1, "lat": 31.0, "lon": 77.0, "tags": {"natural": "peak"}}
    assert len(parse(peak, peak).pois) == 1


def test_parse_skips_roads_and_pedestrian_areas():
    data = parse(
        {"type": "way", "id": 1, "nodes": [1, 2], "tags": {"highway": "primary"}},
        {"type": "way", "id": 2, "nodes": [1, 2, 1], "tags": {"highway": "footway", "area": "yes"}},
    )
    assert data.ways == []


def test_fetch_retries_when_server_is_busy(overpass):
    replies, calls = overpass
    replies += [FakeResponse(429), requests.Timeout(), FakeResponse(200, EMPTY)]
    assert osm.fetch("query") == EMPTY
    assert len(calls) == 3


def test_fetch_gives_up_after_all_attempts(overpass):
    replies, calls = overpass
    replies += [FakeResponse(504)] * 4
    with pytest.raises(osm.OverpassError, match="HTTP 504"):
        osm.fetch("query")
    assert len(calls) == 4


def test_fetch_does_not_retry_a_bad_query(overpass):
    replies, calls = overpass
    replies.append(FakeResponse(400))
    with pytest.raises(requests.HTTPError):
        osm.fetch("query")
    assert len(calls) == 1


def test_fetch_rejects_partial_result_sent_with_status_200(overpass):
    replies, _ = overpass
    replies.append(FakeResponse(200, {**EMPTY, "remark": "runtime error: Query timed out"}))
    with pytest.raises(osm.OverpassError, match="timed out"):
        osm.fetch("query")


def test_download_caches_until_refreshed(overpass, tmp_path):
    replies, calls = overpass
    newer = {**EMPTY, "version": 2}
    replies += [FakeResponse(200, EMPTY), FakeResponse(200, newer)]
    path = tmp_path / "raw" / "shimla.json"

    assert osm.download("shimla", path) == EMPTY
    assert osm.download("shimla", path) == EMPTY
    assert len(calls) == 1
    assert osm.download("shimla", path, refresh=True) == newer
    assert json.loads(path.read_text(encoding="utf-8")) == newer
