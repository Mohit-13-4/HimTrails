import pytest


def places(client, **params):
    response = client.get("/places", params=params)
    assert response.status_code == 200, response.text
    return [(p["kind"], p["name"]) for p in response.json()]


@pytest.mark.parametrize("q", ["jakhu jot", "Jot Jakhu", "jakhu pass trek", "jakhu la"])
def test_finds_a_pass_by_its_name_or_as_a_pass(client, q):
    assert places(client, q=q) == [("pass", "Jakhu Jot")]


def test_lists_passes_first_and_each_place_once(client):
    # The pass is also mapped as a viewpoint, and the peak is mapped twice.
    assert places(client, q="jakh") == [("pass", "Jakhu Jot"), ("peak", "Jakhoo")]


def test_keeps_places_with_the_same_name_far_apart(client):
    assert sorted(places(client, q="shepherd camp")) == [
        ("camp_site", "Shepherd Camp"),
        ("camp_site", "Shepherd camp"),
    ]


def test_a_kind_word_alone_finds_named_places_of_that_kind(client):
    # The sample's other viewpoints have no name.
    assert places(client, q="viewpoint") == [("viewpoint", "Jakhu Jot")]
    assert places(client, q="peak") == [("peak", "Jakhoo")]


def test_place_fields(client):
    [peak] = client.get("/places", params={"q": "jakhoo"}).json()
    assert peak == {
        "osm_type": "node",
        "osm_id": 1010789429,
        "kind": "peak",
        "name": "Jakhoo",
        "ele_m": 2453,
        "lon": 77.18427,
        "lat": 31.10109,
        "osm_url": "https://www.openstreetmap.org/node/1010789429",
    }


def test_limit(client):
    assert len(places(client, q="camp", limit=1)) == 1


def test_nothing_found(client):
    assert places(client, q="nowhere") == []
    assert places(client, q="%%") == []
    assert places(client, q="--") == []


@pytest.mark.parametrize("params", [{}, {"q": "a"}, {"q": "jakhu", "limit": 21}])
def test_bad_parameters_are_rejected(client, params):
    assert client.get("/places", params=params).status_code == 422
