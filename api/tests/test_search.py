import pytest

from himtrails_api.main import elevation
from himtrails_api.search import like_pattern, words


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("Pin Parvati Pass trek", ["pin", "parvati", "pass"]),
        ("Barsheni to Mud", ["barsheni", "mud"]),
        ("Hampta-Pass", ["hampta", "pass"]),
        ("  pass, PASS  ", ["pass"]),
        ("trail", ["trail"]),  # only filler words: keep them
        ("चोटी ट्रेक", ["चोटी", "ट्रेक"]),  # vowel signs stay in their word
        ("--", []),
    ],
)
def test_words(text, expected):
    assert words(text) == expected


def test_like_pattern_takes_wildcards_literally():
    assert like_pattern("50%") == "%50\\%%"
    assert like_pattern("a\\b") == "%a\\\\b%"


@pytest.mark.parametrize(
    ("value", "metres"),
    [("4865", 4865), ("5319 m", 5319), ("2453.4", 2453), ("about 5000", None), ("16,000 ft", None)],
)
def test_elevation(value, metres):
    assert elevation(value) == metres


def test_elevation_missing():
    assert elevation(None) is None
