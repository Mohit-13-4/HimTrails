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


def test_a_place_with_a_description(client):
    response = client.get("/places/node/1")
    assert response.status_code == 200
    place = response.json()
    assert (place["kind"], place["name"]) == ("pass", "Jakhu Jot")
    assert place["description"] == {
        "text": "Jakhu Jot is a pass on Jakhu Hill.",
        "title": "Jakhu Jot",
        "url": "https://en.wikipedia.org/wiki/Jakhu_Jot",
        "license": "CC BY-SA 4.0",
        "license_url": "https://creativecommons.org/licenses/by-sa/4.0/",
        "retrieved_at": "2026-12-23T10:00:00Z",
    }
    assert any("Wikipedia" in credit for credit in place["attribution"])


def test_a_place_without_a_description(client):
    place = client.get("/places/node/1010789429").json()
    assert (place["kind"], place["name"], place["ele_m"]) == ("peak", "Jakhoo", 2453)
    assert place["osm_url"] == "https://www.openstreetmap.org/node/1010789429"
    assert place["description"] is None
    assert not any("Wikipedia" in credit for credit in place["attribution"])


def test_a_place_without_a_name(client):
    place = client.get("/places/node/5").json()
    assert (place["kind"], place["name"], place["description"]) == ("water", None, None)


def test_unknown_place(client):
    assert client.get("/places/way/1").status_code == 404


@pytest.mark.parametrize("path", ["/places/area/1", "/places/node/x"])
def test_bad_place_address(client, path):
    assert client.get(path).status_code == 422
