import hashlib

import osmium
import pytest

from himtrails_pipeline import geofabrik

# A square "state" from (77, 31) to (78, 32), with objects inside, outside and across its edge.
OSM_FILE = """<osm version="0.6">
  <node id="1" version="1" lat="31.0" lon="77.0"/>
  <node id="2" version="1" lat="31.0" lon="78.0"/>
  <node id="3" version="1" lat="32.0" lon="78.0"/>
  <node id="4" version="1" lat="32.0" lon="77.0"/>
  <node id="10" version="1" lat="31.5" lon="77.4"/>
  <node id="11" version="1" lat="31.5" lon="77.6">
    <tag k="mountain_pass" v="yes"/><tag k="name" v="Test Jot"/>
  </node>
  <node id="12" version="1" lat="31.5" lon="78.5"/>
  <node id="13" version="1" lat="31.5" lon="78.6"/>
  <node id="14" version="1" lat="31.7" lon="77.4"/>
  <node id="20" version="1" lat="31.2" lon="77.2">
    <tag k="natural" v="peak"/><tag k="name" v="चोटी"/>
  </node>
  <node id="21" version="1" lat="31.2" lon="79.0"><tag k="natural" v="peak"/></node>
  <way id="100" version="1">
    <nd ref="1"/><nd ref="2"/><nd ref="3"/><nd ref="4"/><nd ref="1"/>
  </way>
  <way id="101" version="1">
    <nd ref="10"/><nd ref="11"/><tag k="highway" v="path"/><tag k="name" v="Inside"/>
  </way>
  <way id="102" version="1"><nd ref="11"/><nd ref="12"/><tag k="highway" v="track"/></way>
  <way id="103" version="1"><nd ref="12"/><nd ref="13"/><tag k="highway" v="path"/></way>
  <way id="104" version="1"><nd ref="10"/><nd ref="11"/><tag k="highway" v="primary"/></way>
  <way id="105" version="1">
    <nd ref="10"/><nd ref="11"/><nd ref="14"/><nd ref="10"/><tag k="tourism" v="camp_site"/>
  </way>
  MORE
  <relation id="1000" version="1">
    <member type="way" ref="100" role="outer"/>
    <tag k="type" v="boundary"/><tag k="boundary" v="administrative"/>
    <tag k="ISO3166-2" v="STATE"/>
  </relation>
</osm>"""


@pytest.fixture
def osm_file(tmp_path):
    """Write the objects above as PBF, the format Geofabrik uses."""

    def write(more="", state="IN-HP", timestamp="2026-01-01T00:00:00Z"):
        xml, pbf = tmp_path / "state.osm", tmp_path / "state.osm.pbf"
        xml.write_text(OSM_FILE.replace("MORE", more).replace("STATE", state), encoding="utf-8")
        header = osmium.io.Header()
        if timestamp:
            header.set("osmosis_replication_timestamp", timestamp)
        with osmium.SimpleWriter(pbf, header=header) as writer:
            for item in osmium.FileProcessor(xml):
                writer.add(item)
        return pbf

    return write


def test_read_clips_to_the_state_but_keeps_crossing_trails_whole(osm_file):
    data = geofabrik.read(osm_file())
    assert data.timestamp == "2026-01-01T00:00:00Z"
    assert [(w.id, w.node_ids) for w in data.ways] == [(101, (10, 11)), (102, (11, 12))]
    assert data.ways[0].tags == {"highway": "path", "name": "Inside"}
    assert data.nodes == {10: (77.4, 31.5), 11: (77.6, 31.5), 12: (78.5, 31.5)}


def test_read_finds_points_of_interest_in_the_state(osm_file):
    pois = geofabrik.read(osm_file()).pois
    assert [(p.osm_type, p.osm_id, p.kind) for p in pois] == [
        ("node", 11, "pass"),  # also part of a trail
        ("node", 20, "peak"),
        ("way", 105, "camp_site"),
    ]
    assert pois[1].tags["name"] == "चोटी"
    assert pois[2].coordinate == pytest.approx((77.5, 31.6))


def test_read_finds_named_hiking_routes_in_the_state(osm_file):
    def relation(relation_id, way_ids, **tags):
        members = "".join(f'<member type="way" ref="{w}" role=""/>' for w in way_ids)
        tags = "".join(f'<tag k="{k}" v="{v}"/>' for k, v in tags.items())
        return f'<relation id="{relation_id}" version="1">{members}{tags}</relation>'

    routes = geofabrik.read(
        osm_file(
            more=relation(201, [102, 101, 104, 103, 101], route="hiking", name="Pass Trek")
            + relation(202, [101, 999], route="foot", name="Partly Missing")
            + relation(203, [103], route="hiking", name="Outside")
            + relation(204, [101], route="hiking")
            + relation(205, [101], route="bus", name="Bus")
        )
    ).routes

    assert [(r.id, r.tags["name"], r.complete) for r in routes] == [
        (201, "Pass Trek", True),
        (202, "Partly Missing", False),
    ]
    # In order, without repeats, including the road (104) and the part outside the state (103).
    assert list(routes[0].lines) == [102, 101, 104, 103]
    assert routes[0].lines[102] == ((77.6, 31.5), (78.5, 31.5))
    assert list(routes[1].lines) == [101]


def test_read_needs_the_state_boundary(osm_file):
    with pytest.raises(ValueError, match="No complete boundary"):
        geofabrik.read(osm_file(state="IN-PB"))


def test_read_needs_the_export_date(osm_file):
    with pytest.raises(ValueError, match="when its data was exported"):
        geofabrik.read(osm_file(timestamp=None))


def test_read_rejects_a_trail_with_missing_nodes(osm_file):
    trail = (
        '<way id="106" version="1"><nd ref="10"/><nd ref="99"/><nd ref="11"/>'
        '<tag k="highway" v="path"/></way>'
    )
    with pytest.raises(ValueError, match="Way 106 has 1 nodes missing"):
        geofabrik.read(osm_file(more=trail))


class FakeResponse:
    def __init__(self, content):
        self.content = content
        self.text = content.decode()

    def __enter__(self):
        return self

    def __exit__(self, *args):
        pass

    def raise_for_status(self):
        pass

    def iter_content(self, chunk_size):
        yield self.content


@pytest.fixture
def server(monkeypatch):
    """Serve `content` with the checksum of `promised`; returns the list of requested URLs."""

    def start(content, promised=None):
        requested = []
        checksum = hashlib.md5(promised or content).hexdigest()

        def get(url, **kwargs):
            requested.append(url)
            return FakeResponse(f"{checksum}  x.pbf".encode() if url.endswith(".md5") else content)

        monkeypatch.setattr(geofabrik.requests, "get", get)
        return requested

    return start


def test_download_caches_until_refreshed(server, tmp_path):
    path = tmp_path / "raw" / "extract.osm.pbf"
    requested = server(b"first")
    geofabrik.download(path)
    geofabrik.download(path)
    assert path.read_bytes() == b"first"
    assert len(requested) == 2  # checksum and file, once

    server(b"second")
    geofabrik.download(path, refresh=True)
    assert path.read_bytes() == b"second"


def test_damaged_download_keeps_the_old_file(server, tmp_path):
    path = tmp_path / "extract.osm.pbf"
    path.write_bytes(b"good")
    server(b"damaged", promised=b"new")
    with pytest.raises(ValueError, match="checksum"):
        geofabrik.download(path, refresh=True)
    assert [file.read_bytes() for file in tmp_path.iterdir()] == [b"good"]
