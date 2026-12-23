import contextlib
import json

import pytest

from himtrails_pipeline import descriptions as d
from himtrails_pipeline.db import load
from himtrails_pipeline.graph import split_ways

CHANSHAL_PASS = (77.9939, 31.1965)  # about 1.9 km north of the peak below
CHANSHAL_PEAK = (77.9939, 31.2135)


@pytest.mark.parametrize(
    ("a", "b"),
    [
        ("Kunzum La", "Kunzum Pass"),
        ("Rupin Ghati", "Rupin Pass"),
        ("Chansal peak", "Chanshal Pass"),
        ("Friendship Peak", "Mount Friendship"),
        ("Mani Mahesh Kailash", "Manimahesh Kailash Peak"),
        ("Pin Parvati Pass", "Pin Parbati Pass"),
        ("Kheerganga", "Khirganga"),
        ("Shilla", "Shilla (mountain)"),
        ("Kangla Tarbo I", "Kangla Tarbo 1"),
        ("Deo Tibba", "DEO TIBBA"),
    ],
)
def test_spellings_of_the_same_name_agree(a, b):
    assert d.similarity(d.name_key(a), d.name_key(b)) == 1


@pytest.mark.parametrize(
    ("a", "b"),
    [
        ("Chau Chau Kang Nilda II", "Chau Chau Kang Nilda"),
        ("Kangla Tarbo II", "Kangla Tarbo 1"),
        ("Mulkila M6", "Mulkila"),
        ("Rasol Jot", "Kasol"),
        ("Bhrigu Peak", "Indrasan"),
    ],
)
def test_different_names_disagree(a, b):
    assert d.similarity(d.name_key(a), d.name_key(b)) < d.SIMILAR


def test_similar_spellings_are_close():
    assert d.similarity(d.name_key("Chansil Ghati"), d.name_key("Chanshal Pass")) >= d.SIMILAR


def test_a_name_made_only_of_kind_words_keeps_them():
    assert d.name_key("Peak").spelling == "peak"


def test_place_from_tags():
    place = d.place_from_tags(
        "node",
        5,
        "peak",
        {
            "name": "गौरी झुंडा",
            "name:en": "Gauri Jhunda",
            "alt_name": "Gauri; Jhunda Peak",
            "wikidata": "Q123",
            "wikipedia": "en:Gauri_Jhunda#Climbing",
        },
        (77.0, 31.0),
    )
    assert place.names == ("Gauri Jhunda", "Gauri", "Jhunda Peak")  # Latin script only
    assert place.wikidata == "Q123"
    assert place.wikipedia == "Gauri Jhunda"


@pytest.mark.parametrize(
    "tags", [{"wikipedia": "sv:Menthosa"}, {"wikipedia": "en:"}, {"wikidata": "not an id"}]
)
def test_place_from_tags_ignores_links_we_cannot_use(tags):
    place = d.place_from_tags("node", 5, "peak", {"name": "Menthosa", **tags}, (77.0, 31.0))
    assert (place.wikidata, place.wikipedia) == (None, None)


def binding(item, title, coord, label=None, aliases="", classes=""):
    row = {
        "item": {"value": f"http://www.wikidata.org/entity/{item}"},
        "title": {"value": title},
        "coord": {"value": coord},
        "aliases": {"value": aliases},
        "classes": {"value": classes},
    }
    if label:
        row["label"] = {"value": label}
    return row


ENTITY = "http://www.wikidata.org/entity/"


def test_parse_articles():
    raw = {
        "results": {
            "bindings": [
                binding(
                    "Q5072574",
                    "Chanshal Pass",
                    "Point(77.9939 31.1965)",
                    label="Chanshal Pass",
                    aliases="Chanshal|Chanshal Valley",
                    classes=f"{ENTITY}Q133056",
                ),
                binding("Q1", "Shimla", "Point(77.17 31.10)", label="Shimla"),
                binding("Q2", "Crater", f"<{ENTITY}Q405> Point(1 2)"),  # on the Moon
            ]
        }
    }
    chanshal, shimla = d.parse_articles(raw)
    assert chanshal == d.Article(
        "Q5072574",
        "Chanshal Pass",
        ("Chanshal Pass", "Chanshal", "Chanshal Valley"),
        CHANSHAL_PASS,
        frozenset({"pass"}),
    )
    assert shimla.classes == frozenset()


def place(kind, name, coordinate, **links):
    return d.Place("node", 1, kind, (name,), coordinate, **links)


def article(title, classes, coordinate, wikidata="Q1"):
    return d.Article(wikidata, title, (title,), coordinate, frozenset(classes))


def matched(places, articles):
    return [(m.place.names[0], m.title, m.how) for m in d.match(places, articles)]


def test_a_place_matches_an_article_about_the_same_kind_of_thing():
    articles = [article("Chanshal Pass", {"pass"}, CHANSHAL_PASS)]
    places = [place("pass", "Chansil Ghati", (77.9939, 31.1970))]
    assert matched(places, articles) == [("Chansil Ghati", "Chanshal Pass", "name")]


def test_a_peak_matches_the_pass_named_after_it():
    articles = [article("Chanshal Pass", {"pass"}, CHANSHAL_PASS)]
    places = [place("peak", "Chansal peak", CHANSHAL_PEAK)]
    assert matched(places, articles) == [("Chansal peak", "Chanshal Pass", "related")]


def test_related_things_need_the_same_name():
    articles = [article("Chanshal Pass", {"pass"}, CHANSHAL_PASS)]
    assert matched([place("peak", "Chansil", CHANSHAL_PEAK)], articles) == []


def test_settlements_and_unrelated_things_are_never_used():
    articles = [
        article("Barog", set(), (77.0, 31.0)),  # a town: no class we use
        article("Bhrigu Lake", {"lake"}, (77.1, 31.0)),
    ]
    places = [place("peak", "Barog Peak", (77.0, 31.0)), place("peak", "Bhrigu", (77.1, 31.0))]
    assert matched(places, articles) == []


@pytest.mark.parametrize(
    ("name", "km", "found"),
    [
        ("Kinnaur Kailash", 10, True),  # the same name, a mountain's width away
        ("Kinnaur Kailash", 14, False),
        ("Kinner Kailash", 2, True),  # a similar name, close by
        ("Kinner Kailash", 5, False),
    ],
)
def test_how_far_a_match_may_be(name, km, found):
    articles = [article("Kinnaur Kailash", {"mountain"}, (78.0, 31.5))]
    north = (78.0, 31.5 + km / 111.2)
    assert bool(matched([place("peak", name, north)], articles)) is found


def test_related_things_must_be_close():
    articles = [article("Thamsar Pass", {"pass"}, (76.8, 32.0))]
    assert matched([place("peak", "Thamsar", (76.8, 32.02))], articles) != []  # 2.2 km
    assert matched([place("peak", "Thamsar", (76.8, 32.04))], articles) == []  # 4.4 km


def test_the_same_kind_of_thing_is_preferred_then_the_nearest():
    articles = [
        article("Manirang Pass", {"pass"}, (78.30, 31.90), "Q10"),
        article("Manirang", {"mountain"}, (78.31, 31.90), "Q11"),
        article("Manirang (mountain)", {"mountain"}, (78.301, 31.90), "Q12"),
    ]
    assert matched([place("peak", "Manirang", (78.30, 31.90))], articles) == [
        ("Manirang", "Manirang (mountain)", "name")
    ]


def test_openstreetmap_links_come_first():
    articles = [
        article("Leo Pargial", {"mountain"}, (78.74, 31.89), "Q1"),
        article("Reo Purgyil", {"mountain"}, (78.75, 31.89), "Q17020614"),
    ]
    by_wikidata = place("peak", "Leo Pargial", (78.74, 31.89), wikidata="Q17020614")
    by_wikipedia = place("peak", "Leo Pargial", (78.74, 31.89), wikipedia="Reo Purgyil")
    assert matched([by_wikidata, by_wikipedia], articles) == [
        ("Leo Pargial", "Reo Purgyil", "tag"),
        ("Leo Pargial", "Reo Purgyil", "tag"),
    ]


def test_a_wikidata_link_without_an_english_article_gives_no_description():
    articles = [article("Mun", {"mountain"}, (77.0, 31.0), "Q5")]
    assert matched([place("peak", "Mun", (77.0, 31.0), wikidata="Q123573425")], articles) == []


def test_first_paragraph():
    extract = "Deo Tibba ( ) is a mountain.\nIt was first climbed in 1952.\nMore."
    assert d.first_paragraph(extract) == "Deo Tibba is a mountain. It was first climbed in 1952."
    long_opening = "A" * 200 + ".\nSecond paragraph."
    assert d.first_paragraph(long_opening) == "A" * 200 + "."
    assert d.first_paragraph("") == ""


def test_long_paragraphs_are_cut_at_a_sentence():
    text = "First sentence is here. " * 40
    cut = d.first_paragraph(text, limit=100)
    assert cut == "First sentence is here. " * 3 + "First sentence is here."
    assert d.first_paragraph("word " * 100, limit=50) == ("word " * 10).strip() + "\u2026"


def test_parse_summaries():
    raw = {
        "query": {
            "normalized": [{"from": "chanshal_Pass", "to": "Chanshal pass"}],
            "redirects": [{"from": "Chanshal pass", "to": "Chanshal Pass"}],
            "pages": [
                {
                    "title": "Chanshal Pass",
                    "fullurl": "https://en.wikipedia.org/wiki/Chanshal_Pass",
                    "extract": "The Chanshal Pass links Dodra Kwar and Rohru.\n\nMore.",
                    "pageprops": {"wikibase_item": "Q5072574"},
                },
                {
                    "title": "Shilla",
                    "fullurl": "x",
                    "extract": "Shilla may mean:",
                    "pageprops": {"disambiguation": ""},
                },
                {"title": "Nowhere", "missing": True},
            ],
        }
    }
    titles = ["chanshal_Pass", "Shilla", "Nowhere"]
    assert d.parse_summaries(raw, titles, "2026-12-23T10:00:00+00:00") == {
        "chanshal_Pass": {
            "title": "Chanshal Pass",
            "url": "https://en.wikipedia.org/wiki/Chanshal_Pass",
            "text": "The Chanshal Pass links Dodra Kwar and Rohru. More.",
            "wikidata": "Q5072574",
            "retrieved_at": "2026-12-23T10:00:00+00:00",
        },
        "Shilla": None,
        "Nowhere": None,
    }


class FakeWikimedia:
    """Answers like Wikidata and Wikipedia, and records what was asked."""

    def __init__(self, articles=(), texts=None):
        self.articles = list(articles)
        self.texts = texts or {}
        self.requests = []

    def __call__(self, url, params):
        self.requests.append((url, params))
        if url == d.WIKIDATA_SPARQL:
            return {"results": {"bindings": self.articles}}
        pages = [
            {"title": t, "fullurl": f"https://en.wikipedia.org/wiki/{t}", "extract": self.texts[t]}
            if t in self.texts
            else {"title": t, "missing": True}
            for t in params["titles"].split("|")
        ]
        return {"query": {"pages": pages}}


def test_downloads_are_kept_and_reused(tmp_path, monkeypatch):
    wikimedia = FakeWikimedia(
        [binding("Q5", "Jakhoo", "Point(77.18 31.10)", classes=f"{ENTITY}Q8502")],
        {f"Peak {i}": f"Peak {i} is a mountain." for i in range(25)},
    )
    monkeypatch.setattr(d, "_get", wikimedia)
    titles = [f"Peak {i}" for i in range(25)] + ["Unknown"]

    assert [a.title for a in d.download_articles(tmp_path / "a.json")] == ["Jakhoo"]
    summaries = d.download_summaries(titles, tmp_path / "s.json")
    assert len(wikimedia.requests) == 3  # one query, then summaries in two batches
    assert summaries["Peak 3"].text == "Peak 3 is a mountain."
    assert "Unknown" not in summaries

    d.download_articles(tmp_path / "a.json")
    assert d.download_summaries(titles, tmp_path / "s.json") == summaries
    assert len(wikimedia.requests) == 3  # nothing asked again, not even the missing page

    d.download_summaries(titles[:1], tmp_path / "s.json", refresh=True)
    assert len(wikimedia.requests) == 4


def summary(title, text="A mountain."):
    return d.Summary(title, f"https://en.wikipedia.org/wiki/{title}", text, "Q1", "2026-12-23")


def test_save_replaces_the_descriptions(conn):
    first = place("peak", "Jakhoo", (77.18, 31.1))
    second = d.Place("way", 2, "pass", ("Jakhu Jot",), (77.19, 31.1))
    d.save(conn, [(d.Match(first, "Jakhoo", "tag"), summary("Jakhoo"))])
    d.save(conn, [(d.Match(second, "Jakhu Jot", "name", 0.1), summary("Jakhu Jot", "A pass."))])
    rows = conn.execute(
        "SELECT osm_type, osm_id, wikidata, title, url, text, retrieved_at::date::text"
        " FROM place_descriptions"
    ).fetchall()
    assert rows == [
        (
            "way",
            2,
            "Q1",
            "Jakhu Jot",
            "https://en.wikipedia.org/wiki/Jakhu Jot",
            "A pass.",
            "2026-12-23",
        )
    ]


def test_descriptions_are_kept_when_trails_are_reloaded(conn, sample):
    segments = split_ways(sample.ways, sample.nodes)
    load(conn, "jakhu", sample, segments)
    d.save(
        conn,
        [(d.Match(place("peak", "Jakhoo", (77.18, 31.1)), "Jakhoo", "tag"), summary("Jakhoo"))],
    )
    load(conn, "jakhu", sample, segments)
    assert conn.execute("SELECT count(*) FROM place_descriptions").fetchone()[0] == 1


def test_command_describes_the_sample_peaks(conn, sample, tmp_path, monkeypatch, capsys):
    load(conn, "jakhu", sample, split_ways(sample.ways, sample.nodes))
    monkeypatch.setattr(d.db, "connect", lambda: contextlib.nullcontext(conn))
    monkeypatch.setattr(
        d,
        "_get",
        FakeWikimedia(
            [
                binding("Q7", "Jakhoo", "Point(77.1843 31.1011)", classes=f"{ENTITY}Q8502"),
                binding("Q8", "Shimla", "Point(77.17 31.10)"),
            ],
            {"Jakhoo": "Jakhoo is a hill in Shimla.\nIt has a temple."},
        ),
    )

    assert d.main(["--raw-dir", str(tmp_path), "--list", "--dry-run"]) == 0
    output = capsys.readouterr().out
    assert "Described:           2 (peak 2)" in output  # Jakhoo is mapped twice
    assert "Jakhoo (name, 0.0 km)" in output
    assert conn.execute("SELECT count(*) FROM place_descriptions").fetchone()[0] == 0

    assert d.main(["--raw-dir", str(tmp_path)]) == 0
    rows = conn.execute("SELECT osm_id, title, text FROM place_descriptions").fetchall()
    assert len(rows) == 2
    assert (1010789429, "Jakhoo", "Jakhoo is a hill in Shimla. It has a temple.") in rows
    assert json.loads((tmp_path / "wikipedia" / "summaries.json").read_text("utf-8"))


def test_command_reports_download_failures(tmp_path, monkeypatch, capsys):
    def fail(url, params):
        raise d.requests.ConnectionError("no network")

    monkeypatch.setattr(d.db, "connect", lambda: contextlib.nullcontext(None))
    monkeypatch.setattr(d, "load_places", lambda conn: [])
    monkeypatch.setattr(d, "_get", fail)
    assert d.main(["--raw-dir", str(tmp_path)]) == 1
    assert "no network" in capsys.readouterr().err
