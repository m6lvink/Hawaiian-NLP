import pytest

from reo.generate.base import Candidate
from reo.generate.compound import buildRecipes, compoundsForConcept, loadRecipes
from reo.generate.rank import rank
from reo.lexicon import store
from reo.lexicon.schema import Entry, Sense
from reo.ortho import stripDiacritics
from reo.search.glosses import headwordsForGloss

ROWS = [
    ["hospital", "no", "sykehus", "syk", "sick,ill", "hus", "house", "concat"],
    ["hospital", "nl", "ziekenhuis", "zieken", "sick", "huis", "house,home", "concat"],
    ["hospital", "hu", "korhaz", "kor", "disease", "haz", "house", "concat"],
    ["hospital", "de", "krankenhaus", "kranken", "sick", "haus", "house,her", "concat"],
    ["lonely", "xx", "onlyword", "only", "one", "word", "he", "concat"],
]


def _entry(headword, glosses, pos="noun"):
    return Entry(
        headword=headword,
        headwordTs=stripDiacritics(headword),
        pos=pos,
        source="test",
        senses=[Sense(gloss=g) for g in glosses],
    )


@pytest.fixture
def conn():
    c = store.connect(":memory:")
    store.insertEntries(
        c,
        [
            _entry("hale", ["house", "building"]),
            _entry("maʻi", ["sick, ill", "sickness"], pos="verb"),
            _entry("kanaka", ["person, human being"]),
            _entry("halemaʻi", ["hospital"]),
            _entry("greenhouse", ["glasshouse (for plants)"]),
        ],
    )
    return c


@pytest.fixture
def recipes(tmp_path):
    tsv = tmp_path / "all.tsv"
    tsv.write_text("\n".join("\t".join(r) for r in ROWS), encoding="utf-8")
    out = tmp_path / "recipes.json"
    assert buildRecipes(tsv, out, minLangs=2) == 1
    return loadRecipes(out)


def test_recipe_counts_languages_and_drops_stopwords(recipes):
    r = recipes["hospital"]
    assert r["langs"] == 4
    assert r["left"]["sick"] == 3 and r["left"]["disease"] == 1
    assert r["right"]["house"] == 4
    assert "her" not in r["right"]


def test_headwords_for_gloss_matches_whole_gloss(conn):
    assert headwordsForGloss(conn, "house") == ["hale"]
    assert headwordsForGloss(conn, "sick") == ["maʻi"]
    assert "greenhouse" not in headwordsForGloss(conn, "house")
    assert headwordsForGloss(conn, "glasshouse") == ["greenhouse"]


def test_compounds_for_concept(conn, recipes):
    cands = compoundsForConcept("hospital", recipes, lambda g: headwordsForGloss(conn, g))
    forms = [c.form for c in cands]
    assert "halemaʻi" in forms and "maʻihale" in forms
    assert all(c.guideline == 6 for c in cands)
    assert compoundsForConcept("unknown", recipes, lambda g: []) == []


def test_rank_penalizes_existing_and_long_forms(conn):
    cands = [
        Candidate("halemaʻi", 6, ["hale", "maʻi"], "exists"),
        Candidate("maʻihale", 6, ["maʻi", "hale"], "novel"),
        Candidate("holoholonameakanu", 6, [], "long"),
        Candidate("strap", 6, [], "invalid"),
    ]
    ranked = rank(cands, conn)
    forms = [c.form for c in ranked]
    assert forms[0] == "maʻihale" and forms[-1] == "halemaʻi"
    assert forms.index("maʻihale") < forms.index("holoholonameakanu")
    assert ranked[0].scores["novel"] == 1.0 and ranked[-1].scores["novel"] == 0.0
    assert "strap" not in forms
