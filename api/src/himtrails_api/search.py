"""Turning what someone types into words to look for."""

import re

# Words people add to a search that names rarely contain, as in "Hampta Pass trek".
FILLER_WORDS = frozenset(
    {
        "trek", "treks", "trekking", "trail", "trails", "hike", "hikes", "hiking",
        "walk", "walks", "route", "routes", "the", "to", "via",
    }
)  # fmt: skip

# Words that also match a place's kind, not only its name. OpenStreetMap often names a pass in a
# local language, such as "Indrahar Jot" or "Kunzum La", so "indrahar pass" should still find it.
KIND_WORDS = {
    "pass": "pass",
    "passes": "pass",
    "la": "pass",
    "jot": "pass",
    "ghati": "pass",
    "gali": "pass",
    "peak": "peak",
    "summit": "peak",
    "camp": "camp_site",
    "campsite": "camp_site",
    "camping": "camp_site",
    "viewpoint": "viewpoint",
    "water": "water",
    "spring": "water",
}

# Spaces and punctuation separate words. Letters of any script, including the vowel signs of
# Devanagari, stay part of their word.
SEPARATORS = re.compile(r"[\s,.;:!?/\\()\[\]{}\"'‘’“”&+_-]+")


def words(text: str) -> list[str]:
    """The distinct words to look for, in lower case and without filler words.

    If every word is a filler word, they are all kept, so a search for "trail" still finds trails
    with that word in their name.
    """
    found = list(dict.fromkeys(word for word in SEPARATORS.split(text.lower()) if word))
    return [word for word in found if word not in FILLER_WORDS] or found


def like_pattern(word: str) -> str:
    """An ILIKE pattern matching the word anywhere, with wildcards in it taken literally."""
    escaped = word.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return f"%{escaped}%"
