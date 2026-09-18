import pytest

from reo.phon import isValidHawaiian, moraCount, syllabify


@pytest.mark.parametrize(
    "word",
    ["aloha", "ʻāina", "hoʻomaʻemaʻe", "poelele", "lāhulu", "ʻokikene", "naelona", "Hawaiʻi"],
)
def test_valid_words(word):
    assert isValidHawaiian(word)


@pytest.mark.parametrize("word", ["", "strap", "kab", "nylon", "oxygen", "hale ma'ik"])
def test_invalid_words(word):
    assert not isValidHawaiian(word)


def test_valid_phrase_with_space_and_hyphen():
    assert isValidHawaiian("hale maʻi")
    assert isValidHawaiian("kālai-aopaku")


@pytest.mark.parametrize(
    "word,expected",
    [
        ("aloha", ["a", "lo", "ha"]),
        ("ʻāina", ["ʻāi", "na"]),
        ("hoʻomaʻemaʻe", ["ho", "ʻo", "ma", "ʻe", "ma", "ʻe"]),
        ("poelele", ["po", "e", "le", "le"]),
        ("kaua", ["kau", "a"]),
        ("lāhulu", ["lā", "hu", "lu"]),
        ("ikehu", ["i", "ke", "hu"]),
        ("hale maʻi", ["ha", "le", "ma", "ʻi"]),
    ],
)
def test_syllabify(word, expected):
    assert syllabify(word) == expected


def test_syllabify_rejects_invalid():
    with pytest.raises(ValueError):
        syllabify("strap")


def test_mora_count():
    assert moraCount("aloha") == 3
    assert moraCount("ʻāina") == 3
    assert moraCount("kāne") == 3
