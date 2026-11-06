import pytest

from reo.lexicon import store
from reo.lexicon.schema import Entry, Sense
from reo.search.exists import candidateStems, editDistance, lookup


def _entry(headword, gloss, pos="noun"):
    from reo.ortho import stripDiacritics

    return Entry(
        headword=headword,
        headwordTs=stripDiacritics(headword),
        pos=pos,
        source="test",
        senses=[Sense(gloss=gloss)],
    )


@pytest.fixture
def conn():
    c = store.connect(":memory:")
    store.insertEntries(
        c,
        [
            _entry("ia", "he, she, it"),
            _entry("iā", "accusative marker"),
            _entry("ʻia", "passive marker"),
            _entry("iʻa", "fish"),
            _entry("hale", "house"),
            _entry("haumia", "pollution, defiled"),
            _entry("maʻemaʻe", "clean"),
            _entry("ulia", "accident"),
            _entry("ala", "path"),
            _entry("ʻala", "fragrance"),
        ],
    )
    store.insertFreq(c, [("ia", "ia", 7446), ("hale", "hale", 900)], "test")
    return c


def test_exact_and_same_traditional_spelling(conn):
    r = lookup(conn, "iʻa")
    assert [e.headword for e in r.exact] == ["iʻa"]
    assert {e.headword for e in r.sameSpellingTs} == {"ia", "iā", "ʻia"}
    assert r.found


def test_traditional_query_lists_all_variants(conn):
    r = lookup(conn, "ia")
    assert [e.headword for e in r.exact] == ["ia"]
    assert {e.headword for e in r.sameSpellingTs} == {"iā", "ʻia", "iʻa"}
    assert r.corpusCount == 7446


def test_near_miss_skipped_for_short_words(conn):
    assert lookup(conn, "ie").nearMiss == []


def test_near_miss(conn):
    r = lookup(conn, "hala")
    assert not r.found
    assert sorted(e.headword for e in r.nearMiss) == ["ala", "hale", "ʻala"]


def test_stems_surface_base_forms(conn):
    r = lookup(conn, "hoʻomaʻemaʻe")
    assert "maʻemaʻe" in r.stems
    r = lookup(conn, "ulialia")
    assert "ulia" in r.stems
    # ala and ʻala share a traditional spelling --> one stem section, not two identical ones
    r = lookup(conn, "hoʻāla")
    assert list(r.stems) == ["ala"]
    assert {e.headword for e in r.stems["ala"]} == {"ala", "ʻala"}


def test_candidate_stems():
    assert "paʻapūhia" in candidateStems("hoʻopaʻapūhia")
    assert "koi" in candidateStems("koina")
    assert "ulia" in candidateStems("ulialia")


def test_gloss_search(conn):
    hits = store.searchGloss(conn, "pollution")
    assert [e.headword for e in hits] == ["haumia"]


def test_edit_distance():
    assert editDistance("hale", "hala") == 1
    assert editDistance("hale", "hale") == 0
    assert editDistance("kai", "kaikai") == 3


def test_stems_are_valid_and_not_from_pseudo_prefixes():
    from reo.search.exists import reduplicationStems

    assert candidateStems("ʻohana") == ["ʻoha"]
    assert candidateStems("hoʻokipa") == ["kipa"]
    assert candidateStems("hōkū") == []
    assert candidateStems("hana") == []
    assert "hoki" in reduplicationStems("hohoki")
    assert "lani" in reduplicationStems("lalani")


def test_causative_allomorph_stems():
    assert "ala" in candidateStems("hoʻāla")
    assert "ʻike" in candidateStems("hōʻike")
    assert candidateStems("hōkū") == []
    assert candidateStems("hoʻi") == []
    # one-syllable bases survive only as their long-vowel readings (ā, ʻā)
    assert {"ā", "ʻā"} <= set(candidateStems("hoʻā"))
