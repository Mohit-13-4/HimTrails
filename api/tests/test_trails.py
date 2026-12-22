import pytest
from conftest import NO_ELEVATION, ROUTE_WAYS


def ids(response):
    assert response.status_code == 200, response.text
    return [item["id"] for item in response.json()["items"]]


def test_health(client):
    body = client.get("/health").json()
    assert body["status"] == "ok"
    assert body["area"] == "jakhu"


def test_list_is_paged_and_sorted_by_name(client, all_trails):
    first = client.get("/trails").json()
    assert first["total"] == len(all_trails) == 30
    assert (first["limit"], first["offset"], len(first["items"])) == (20, 0, 20)
    # Named trails come first, then the rest in id order.
    assert [t["name"] for t in all_trails[:2]] == ["Sabji Mandi", "Tibetan Market"]
    unnamed = [t["id"] for t in all_trails[2:]]
    assert unnamed == sorted(unnamed)
    assert len({t["id"] for t in all_trails}) == 30


def test_summary_fields(all_trails):
    trail = next(t for t in all_trails if t["id"] == ROUTE_WAYS[0])
    assert trail["routes"] == [{"id": 5, "name": "Jakhu Temple Walk"}]
    assert trail["highway"] == "footway"
    assert trail["length_m"] == pytest.approx(454, abs=1)
    assert trail["difficulty"] in {"easy", "moderate", "hard", "very_hard"}
    min_lon, min_lat, max_lon, max_lat = trail["bbox"]
    assert min_lon < max_lon and min_lat < max_lat


def test_search_by_trail_or_route_name(client):
    assert ids(client.get("/trails", params={"q": "tibet"})) == [87018278]
    assert sorted(ids(client.get("/trails", params={"q": "TEMPLE walk"}))) == sorted(ROUTE_WAYS)
    assert ids(client.get("/trails", params={"q": "%%"})) == []  # wildcards are literal


@pytest.mark.parametrize("q", ["market tibetan", "Tibetan Market trail", "tibetan-market"])
def test_search_words_match_in_any_order(client, q):
    assert ids(client.get("/trails", params={"q": q})) == [87018278]


def test_search_needs_every_word(client):
    assert ids(client.get("/trails", params={"q": "tibetan temple"})) == []
    assert ids(client.get("/trails", params={"q": "--"})) == []  # no words at all


def test_search_words_can_match_the_trail_and_its_route(client):
    # "walk" is ignored; "jakhu temple" is the route's name
    assert sorted(ids(client.get("/trails", params={"q": "walk temple jakhu"}))) == sorted(
        ROUTE_WAYS
    )


def test_named_filter(client):
    named = ids(client.get("/trails", params={"named": True}))
    assert sorted(named) == sorted([87018278, 173019640, *ROUTE_WAYS])
    assert client.get("/trails", params={"named": False}).json()["total"] == 26


def test_length_filter_and_sort(client, all_trails):
    longer = ids(client.get("/trails", params={"min_length_km": 0.25, "sort": "-length"}))
    assert longer == [484816192, 87018278, 87009827, 87006961]
    short = client.get("/trails", params={"max_length_km": 0.05, "limit": 100}).json()
    assert short["total"] == sum(t["length_m"] <= 50 for t in all_trails)
    assert all(t["length_m"] <= 50 for t in short["items"])


def test_gain_filter(client, all_trails):
    gains = sorted(t["gain_m"] for t in all_trails if t["gain_m"] is not None)
    middle = gains[len(gains) // 2]
    found = client.get("/trails", params={"min_gain_m": middle, "limit": 100}).json()
    assert found["total"] == sum(g >= middle for g in gains)
    at_most = client.get("/trails", params={"max_gain_m": middle, "limit": 100}).json()
    assert at_most["total"] == sum(g <= middle for g in gains)
    by_gain = ids(client.get("/trails", params={"sort": "-gain", "limit": 100}))
    assert by_gain[-1] == NO_ELEVATION  # unknown gain sorts last


def test_difficulty_filter(client, all_trails):
    for level in ("easy", "moderate", "hard", "very_hard"):
        found = ids(client.get("/trails", params={"difficulty": level, "limit": 100}))
        assert sorted(found) == sorted(t["id"] for t in all_trails if t["difficulty"] == level)
    both = client.get("/trails", params=[("difficulty", "easy"), ("difficulty", "hard")]).json()
    assert both["total"] == sum(t["difficulty"] in ("easy", "hard") for t in all_trails)
    assert client.get("/trails", params={"difficulty": "extreme"}).status_code == 422


def test_highway_filter(client, all_trails):
    steps = client.get("/trails", params={"highway": "steps", "limit": 100}).json()
    assert steps["total"] == sum(t["highway"] == "steps" for t in all_trails) == 13


def test_bbox_filter(client, all_trails):
    everything = client.get("/trails", params={"bbox": "77,31,78,32"}).json()
    assert everything["total"] == 30
    assert client.get("/trails", params={"bbox": "76,30,76.1,30.1"}).json()["total"] == 0
    trail = next(t for t in all_trails if t["id"] == 87018278)
    assert 87018278 in ids(
        client.get("/trails", params={"bbox": ",".join(map(str, trail["bbox"])), "limit": 100})
    )


@pytest.mark.parametrize(
    "params",
    [
        {"bbox": "77,31,78"},
        {"bbox": "a,b,c,d"},
        {"bbox": "78,31,77,32"},
        {"limit": 0},
        {"limit": 101},
        {"sort": "id"},
        {"q": "a"},
        {"min_length_km": -1},
    ],
)
def test_bad_parameters_are_rejected(client, params):
    assert client.get("/trails", params=params).status_code == 422


def test_trail_detail(client):
    trail = client.get("/trails/87018278").json()
    assert trail["name"] == "Tibetan Market"
    assert trail["tags"]["highway"] == "footway"
    assert trail["osm_url"] == "https://www.openstreetmap.org/way/87018278"
    assert trail["geometry"]["type"] == "LineString"
    assert len(trail["geometry"]["coordinates"]) == 12
    profile = trail["profile"]
    assert profile[0][0] == 0
    assert profile[-1][0] == pytest.approx(trail["length_m"], abs=1)
    assert trail["min_ele_m"] <= trail["max_ele_m"]
    assert all(trail[key] == round(trail[key]) for key in ("length_m", "gain_m", "max_ele_m"))
    assert any("Copernicus" in line for line in trail["attribution"])


def test_trail_without_elevation(client):
    trail = client.get(f"/trails/{NO_ELEVATION}").json()
    assert trail["profile"] is None
    assert trail["difficulty"] is None and trail["gain_m"] is None
    assert not any("Copernicus" in line for line in trail["attribution"])


def test_unknown_trail(client):
    assert client.get("/trails/1").status_code == 404
    assert client.get("/trails/1/gpx").status_code == 404
