"""Find a short description of each named place in English Wikipedia, and store it.

Wikidata knows where the subject of each Wikipedia article is, and what it is: a mountain, a pass, a
lake. A place gets the article OpenStreetMap links it to, with a `wikipedia` or `wikidata` tag, or
else a nearby article about the same kind of thing with the same name. Places without one get no
description.
"""

import argparse
import json
import re
import sys
import unicodedata
from collections import Counter
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import UTC, datetime
from difflib import SequenceMatcher
from pathlib import Path

import psycopg
import requests

from himtrails_pipeline import db
from himtrails_pipeline.basemap import BBOX
from himtrails_pipeline.graph import length_m
from himtrails_pipeline.osm import USER_AGENT, Coordinate

WIKIDATA_SPARQL = "https://query.wikidata.org/sparql"
WIKIPEDIA_API = "https://en.wikipedia.org/w/api.php"
SUMMARIES_PER_REQUEST = 20  # the most intros Wikipedia returns at once

# Wikidata classes a place can be described by, with their subclasses (a volcano is a mountain)
CLASSES = {
    "Q8502": "mountain",
    "Q54050": "mountain",  # hill
    "Q207326": "mountain",  # summit
    "Q133056": "pass",
    "Q23397": "lake",
    "Q7777019": "meadow",
    "Q124714": "spring",
}

# For each kind of place: articles about the same kind of thing, and about related things, such as
# the pass a peak is named after. Towns and villages are never used: their articles describe the
# settlement, not the peak or campsite that shares its name.
SAME = {"peak": {"mountain"}, "pass": {"pass"}, "water": {"spring"}}
RELATED = {
    "peak": {"pass"},
    "pass": {"mountain"},
    "viewpoint": {"mountain", "pass"},
    "camp_site": {"lake", "meadow", "mountain", "pass"},
    "water": {"lake"},
}

# How far an article's subject may be from the place, in km. Mountains are large and sources put
# them in different places, so the same name may be further away than a similar one.
SAME_NAME_KM = 12
SIMILAR_NAME_KM = 3
RELATED_KM = 3
SIMILAR = 0.8  # how alike two spellings must be, from 0 to 1, to be the same name

# Words for the kind of place, which names add or leave out: Kunzum La is Kunzum Pass.
KIND_WORDS = {
    *("peak", "mount", "mountain", "mt", "summit", "top", "hill"),
    *("pass", "la", "jot", "ghati", "gali"),
    *("lake", "camp", "campsite", "camping", "site", "viewpoint", "view", "point", "spring"),
}
ROMAN = {"i": "1", "ii": "2", "iii": "3", "iv": "4", "v": "5", "vi": "6", "vii": "7", "viii": "8"}
NAME_TAGS = ("name:en", "name", "int_name", "official_name", "alt_name", "old_name")


@dataclass(frozen=True)
class Place:
    """A place from the pois table."""

    osm_type: str
    osm_id: int
    kind: str
    names: tuple[str, ...]  # names in Latin script
    coordinate: Coordinate
    wikidata: str | None = None  # from its wikidata tag
    wikipedia: str | None = None  # English article named in its wikipedia tag


@dataclass(frozen=True)
class Article:
    """An English Wikipedia article whose subject Wikidata places at a point."""

    wikidata: str
    title: str
    names: tuple[str, ...]
    coordinate: Coordinate
    classes: frozenset[str]  # values of CLASSES


@dataclass(frozen=True)
class Match:
    place: Place
    title: str
    how: str  # "tag", "name", or "related" for a related place's name
    distance_km: float | None = None


@dataclass(frozen=True)
class Summary:
    title: str
    url: str
    text: str
    wikidata: str | None
    retrieved_at: str  # ISO 8601


@dataclass(frozen=True)
class NameKey:
    spelling: str  # the name's words, simplified so that common spellings of it agree
    numbers: frozenset[str]  # numbers in the name, which tell peaks of a group apart


def name_key(name: str) -> NameKey:
    """Chansal Peak and Chanshal Pass have the same key, as do Kunzum La and Kunzum Pass."""
    text = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode().lower()
    text = re.sub(r"\(.*?\)", " ", text)  # Shilla (mountain)
    words = [ROMAN.get(word, word) for word in re.findall(r"[a-z0-9]+", text)]
    numbers = frozenset(word for word in words if any(c.isdigit() for c in word))
    words = [word for word in words if word not in numbers]
    spelling = "".join([word for word in words if word not in KIND_WORDS] or words)
    # Spellings of Indian names vary: Chanshal or Chansal, Parvati or Parbati, Kheer or Khir
    spelling = re.sub(r"([bcdgjkpst])h", r"\1", spelling)
    for variant, plain in (("w", "v"), ("b", "v"), ("ee", "i"), ("oo", "u"), ("aa", "a")):
        spelling = spelling.replace(variant, plain)
    spelling = re.sub(r"(.)\1+", r"\1", spelling)
    return NameKey(spelling, numbers)


def similarity(a: NameKey, b: NameKey) -> float:
    """1 for the same name, down to 0.

    Names with different numbers are never alike, nor are names starting with different letters:
    Rasol is not Kasol.
    """
    if a.numbers != b.numbers or not a.spelling or not b.spelling:
        return 0.0
    if a.spelling[0] != b.spelling[0]:
        return 0.0
    if a.spelling == b.spelling:
        return 1.0
    return SequenceMatcher(None, a.spelling, b.spelling).ratio()


def distance_km(a: Coordinate, b: Coordinate) -> float:
    return length_m([a, b]) / 1000


def place_from_tags(
    osm_type: str, osm_id: int, kind: str, tags: dict[str, str], coordinate: Coordinate
) -> Place:
    names = []
    for key in NAME_TAGS:
        for name in tags.get(key, "").split(";"):
            name = name.strip()
            if re.search("[A-Za-z]", name) and name not in names:
                names.append(name)
    wikidata = tags.get("wikidata", "").strip()
    language, _, title = tags.get("wikipedia", "").partition(":")
    title = title.split("#")[0].strip().replace("_", " ")
    return Place(
        osm_type,
        osm_id,
        kind,
        tuple(names),
        coordinate,
        wikidata if re.fullmatch(r"Q\d+", wikidata) else None,
        title if language.strip() == "en" and title else None,
    )


def load_places(conn: psycopg.Connection) -> list[Place]:
    """Places with a name, or a link to Wikipedia or Wikidata."""
    rows = conn.execute(
        "SELECT osm_type, osm_id, kind, tags, ST_X(geom), ST_Y(geom) FROM pois WHERE tags ?| %s",
        ([*NAME_TAGS, "wikidata", "wikipedia"],),
    ).fetchall()
    places = [place_from_tags(t, i, kind, tags, (x, y)) for t, i, kind, tags, x, y in rows]
    return [p for p in places if p.names or p.wikidata or p.wikipedia]


def articles_query(bbox: tuple[float, float, float, float] = BBOX) -> str:
    """SPARQL for things with coordinates in `bbox` and an English Wikipedia article."""
    west, south, east, north = bbox
    classes = " ".join(f"wd:{item}" for item in CLASSES)
    return f"""
SELECT ?item ?title ?label ?coord
       (GROUP_CONCAT(DISTINCT ?alias; separator="|") AS ?aliases)
       (GROUP_CONCAT(DISTINCT ?class; separator="|") AS ?classes)
WHERE {{
  SERVICE wikibase:box {{
    ?item wdt:P625 ?coord .
    bd:serviceParam wikibase:cornerSouthWest "Point({west} {south})"^^geo:wktLiteral .
    bd:serviceParam wikibase:cornerNorthEast "Point({east} {north})"^^geo:wktLiteral .
  }}
  ?article schema:about ?item ; schema:isPartOf <https://en.wikipedia.org/> ; schema:name ?title .
  OPTIONAL {{ ?item rdfs:label ?label . FILTER(LANG(?label) = "en") }}
  OPTIONAL {{ ?item skos:altLabel ?alias . FILTER(LANG(?alias) = "en") }}
  OPTIONAL {{ VALUES ?class {{ {classes} }} ?item wdt:P31/wdt:P279* ?class . }}
}}
GROUP BY ?item ?title ?label ?coord
"""


def _last_part(uri: str) -> str:
    return uri.rsplit("/", 1)[-1]


def parse_articles(raw: dict) -> list[Article]:
    """Articles from a Wikidata query result. One with several coordinates appears once for each."""
    articles = []
    for row in raw["results"]["bindings"]:
        # Points on Earth have no globe prefix, unlike those on the Moon or Mars
        point = re.fullmatch(r"Point\((-?[\d.]+) (-?[\d.]+)\)", row["coord"]["value"])
        if not point:
            continue
        title = row["title"]["value"]
        label = row.get("label", {}).get("value")
        aliases = row.get("aliases", {}).get("value", "").split("|")
        names = dict.fromkeys(name for name in (title, label, *aliases) if name)
        classes = (_last_part(uri) for uri in row.get("classes", {}).get("value", "").split("|"))
        articles.append(
            Article(
                _last_part(row["item"]["value"]),
                title,
                tuple(names),
                (float(point[1]), float(point[2])),
                frozenset(CLASSES[item] for item in classes if item in CLASSES),
            )
        )
    return articles


def _by_name(
    place: Place, candidates: list[tuple[Article, list[NameKey]]]
) -> tuple[tuple, Match] | None:
    same, related = SAME.get(place.kind, set()), RELATED.get(place.kind, set())
    keys = [name_key(name) for name in place.names]
    lon, lat = place.coordinate
    best = None
    for article, article_keys in candidates:
        if not article.classes & (same | related):
            continue
        # About 0.11 degrees of latitude and 0.13 of longitude to 12 km: skip the far ones quickly
        if abs(article.coordinate[1] - lat) > 0.12 or abs(article.coordinate[0] - lon) > 0.15:
            continue
        distance = distance_km(place.coordinate, article.coordinate)
        alike = max((similarity(a, b) for a in keys for b in article_keys), default=0.0)
        if article.classes & same and (
            (alike == 1 and distance <= SAME_NAME_KM)
            or (alike >= SIMILAR and distance <= SIMILAR_NAME_KM)
        ):
            rank, how = (2, alike, -distance), "name"
        elif article.classes & related and alike == 1 and distance <= RELATED_KM:
            rank, how = (1, alike, -distance), "related"
        else:
            continue
        if best is None or rank > best[0]:
            best = (rank, Match(place, article.title, how, round(distance, 1)))
    return best


def match(places: Iterable[Place], articles: list[Article]) -> list[Match]:
    """The article that describes each place, for the places that have one."""
    by_wikidata = {article.wikidata: article for article in articles}
    candidates = [
        (article, [name_key(name) for name in article.names])
        for article in articles
        if article.classes
    ]
    matches = []
    for place in places:
        if place.wikipedia:
            matches.append(Match(place, place.wikipedia, "tag"))
        elif place.wikidata:
            # The tag says what the place is. Without an English article, no other one will do.
            if article := by_wikidata.get(place.wikidata):
                matches.append(Match(place, article.title, "tag"))
        elif found := _by_name(place, candidates):
            matches.append(found[1])
    return matches


EMPTY_BRACKETS = re.compile(r"\s*\([\s,;:.\u2013-]*\)")  # left where Wikipedia drops a template
SENTENCE_END = re.compile(r"[.!?](?=\s|$)")


def first_paragraph(extract: str, limit: int = 600) -> str:
    """The article's first paragraph, cut at the end of a sentence to about `limit` characters."""
    paragraphs = [" ".join(line.split()) for line in EMPTY_BRACKETS.sub("", extract).split("\n")]
    paragraphs = [p for p in paragraphs if p]
    if not paragraphs:
        return ""
    text = paragraphs[0]
    if len(text) < 150 and len(paragraphs) > 1:  # a one-line opening says little
        text = f"{text} {paragraphs[1]}"
    if len(text) <= limit:
        return text
    ends = [m.end() for m in SENTENCE_END.finditer(text, 0, limit + 1)]
    if ends and ends[-1] >= limit // 3:
        return text[: ends[-1]]
    return text[:limit].rsplit(" ", 1)[0] + "\u2026"


def summaries_params(titles: list[str]) -> dict[str, str]:
    return {
        "action": "query",
        "format": "json",
        "formatversion": "2",
        "prop": "extracts|info|pageprops",
        "exintro": "1",
        "explaintext": "1",
        "exlimit": str(SUMMARIES_PER_REQUEST),
        "inprop": "url",
        "ppprop": "disambiguation|wikibase_item",
        "redirects": "1",
        "titles": "|".join(titles),
    }


def parse_summaries(raw: dict, titles: list[str], retrieved_at: str) -> dict[str, dict | None]:
    """Each title's summary, as stored in the cache. None for a missing or disambiguation page."""
    query = raw.get("query", {})
    final = {title: title for title in titles}
    for step in ("normalized", "redirects"):  # Wikipedia reports both, in this order
        moves = {move["from"]: move["to"] for move in query.get(step, [])}
        final = {title: moves.get(now, now) for title, now in final.items()}
    pages = {page["title"]: page for page in query.get("pages", [])}

    result: dict[str, dict | None] = {}
    for title, now in final.items():
        page = pages.get(now, {})
        props = page.get("pageprops", {})
        text = first_paragraph(page.get("extract", ""))
        if not text or page.get("missing") or "disambiguation" in props:
            result[title] = None
        else:
            result[title] = {
                "title": page["title"],
                "url": page["fullurl"],
                "text": text,
                "wikidata": props.get("wikibase_item"),
                "retrieved_at": retrieved_at,
            }
    return result


def _get(url: str, params: dict[str, str]) -> dict:
    response = requests.get(
        url, params=params, headers={"User-Agent": USER_AGENT}, timeout=(15, 120)
    )
    response.raise_for_status()
    return response.json()


def _write_json(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    # Write then rename, so an interrupted run never leaves a truncated cache file.
    partial = path.with_suffix(".part")
    partial.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    partial.replace(path)


def download_articles(path: Path, refresh: bool = False) -> list[Article]:
    """Articles about things in and around the state, reusing the copy at `path`."""
    if refresh or not path.exists():
        _write_json(path, _get(WIKIDATA_SPARQL, {"query": articles_query(), "format": "json"}))
    return parse_articles(json.loads(path.read_text(encoding="utf-8")))


def download_summaries(
    titles: Iterable[str], path: Path, refresh: bool = False
) -> dict[str, Summary]:
    """Each article's opening paragraph, fetching only those not already saved at `path`."""
    titles = list(dict.fromkeys(titles))
    saved = {} if refresh or not path.exists() else json.loads(path.read_text(encoding="utf-8"))
    missing = [title for title in titles if title not in saved]
    for start in range(0, len(missing), SUMMARIES_PER_REQUEST):
        batch = missing[start : start + SUMMARIES_PER_REQUEST]
        now = datetime.now(UTC).isoformat(timespec="seconds")
        saved.update(parse_summaries(_get(WIKIPEDIA_API, summaries_params(batch)), batch, now))
        _write_json(path, saved)
    return {title: Summary(**saved[title]) for title in titles if saved.get(title)}


def save(conn: psycopg.Connection, described: Iterable[tuple[Match, Summary]]) -> None:
    """Replace the stored descriptions with these, in one transaction."""
    with conn.transaction(), conn.cursor() as cur:
        cur.execute(db.read_sql("descriptions.sql"))
        cur.execute("DELETE FROM place_descriptions")
        with cur.copy(
            "COPY place_descriptions (osm_type, osm_id, wikidata, title, url, text, retrieved_at)"
            " FROM STDIN"
        ) as copy:
            for found, summary in described:
                place = found.place
                copy.write_row(
                    (place.osm_type, place.osm_id, summary.wikidata, summary.title)
                    + (summary.url, summary.text, summary.retrieved_at)
                )


def report(
    places: list[Place], articles: list[Article], described: list[tuple[Match, Summary]]
) -> str:
    kinds = Counter(found.place.kind for found, _ in described)
    by_kind = ", ".join(f"{kind} {n}" for kind, n in kinds.most_common())
    hows = Counter(found.how for found, _ in described)
    rows = [
        ("Places", len(places)),
        (
            "Wikipedia articles",
            f"{len({a.title for a in articles})} in the area,"
            f" {len({a.title for a in articles if a.classes})} about mountains, passes, lakes"
            " or springs",
        ),
        ("Described", f"{len(described)} ({by_kind or 'none'})"),
        (
            "Found by",
            f"OpenStreetMap tag {hows['tag']}, name {hows['name']},"
            f" a related place's name {hows['related']}",
        ),
    ]
    return "\n".join(f"{label + ':':<21}{value}" for label, value in rows)


def listing(described: list[tuple[Match, Summary]]) -> str:
    lines = []
    for found, summary in sorted(described, key=lambda d: (d[0].place.kind, d[0].place.names)):
        place = found.place
        name = place.names[0] if place.names else f"{place.osm_type}/{place.osm_id}"
        how = found.how if found.distance_km is None else f"{found.how}, {found.distance_km} km"
        lines.append(f"{place.kind:<10} {name[:32]:<32} {summary.title} ({how})")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="himtrails-descriptions", description=__doc__)
    parser.add_argument("--refresh", action="store_true", help="download again, ignoring the cache")
    parser.add_argument("--list", action="store_true", help="list each place and its article")
    parser.add_argument("--dry-run", action="store_true", help="don't write to the database")
    parser.add_argument(
        "--raw-dir", type=Path, default=Path("data/raw"), help="download cache (default: data/raw)"
    )
    args = parser.parse_args(argv)
    cache = args.raw_dir / "wikipedia"

    try:
        with db.connect() as conn:
            places = load_places(conn)
            articles = download_articles(cache / "wikidata-places.json", args.refresh)
            matches = match(places, articles)
            summaries = download_summaries(
                (found.title for found in matches), cache / "summaries.json", args.refresh
            )
            described = [(m, summaries[m.title]) for m in matches if m.title in summaries]
            print(report(places, articles, described))
            if args.list:
                print(listing(described))
            if args.dry_run:
                print("Dry run: database not changed")
                return 0
            save(conn, described)
        print("Saved to PostGIS")
    except (requests.RequestException, psycopg.Error, OSError, ValueError, KeyError) as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1
    return 0
