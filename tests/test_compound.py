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
    ["hospital", "fi", "x", "x", "sick", "y", "nice", "concat"],
    ["hospital", "xx", "hospitalx", "hospital", "hospital", "x", "house", "drop left"],
    ["ice cream", "de", "eiscreme", "eis", "ice", "creme", "cream", "concat"],
    ["ice cream", "nl", "ijsroom", "ijs", "ice", "room", "cream", "concat"],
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
            _entry("maʻemaʻe", ["to be clean"], pos="verb"),
        ],
    )
    return c


@pytest.fixture
def recipes(tmp_path):
    tsv = tmp_path / "all.tsv"
    tsv.write_text("\n".join("\t".join(r) for r in ROWS), encoding="utf-8")
    out = tmp_path / "recipes.json"
    assert buildRecipes(tsv, out, minLangs=2) == 2
    return loadRecipes(out)


def test_recipe_support_is_joint_not_marginal(recipes):
    pairs = {(lg, rg): n for lg, rg, n in recipes["hospital"]["pairs"]}
    assert pairs[("sick", "house")] == 3  # no, nl, de: attested together
    assert pairs[("disease", "house")] == 1
    assert ("sick", "nice") in pairs and pairs[("sick", "nice")] == 1  # only fi
    assert ("sick", "her") not in pairs  # stopword
    assert ("hospital", "house") not in pairs  # self reference


def test_multiword_concept_keeps_its_own_parts(recipes):
    pairs = {(lg, rg) for lg, rg, _ in recipes["ice cream"]["pairs"]}
    assert ("ice", "cream") in pairs


def test_headwords_for_gloss_matches_whole_gloss(conn):
    assert headwordsForGloss(conn, "house") == ["hale"]
    assert headwordsForGloss(conn, "sick") == ["maʻi"]
    assert "greenhouse" not in headwordsForGloss(conn, "house")
    assert headwordsForGloss(conn, "glasshouse") == ["greenhouse"]
    assert "maʻemaʻe" in headwordsForGloss(conn, "clean")


def test_compounds_for_concept(conn, recipes):
    cands = compoundsForConcept("hospital", recipes, lambda g: headwordsForGloss(conn, g))
    byForm = {c.form: c for c in cands}
    assert "halemaʻi" in byForm and "maʻihale" in byForm
    assert byForm["halemaʻi"].scores["support"] == 3
    assert all(c.guideline == 6 for c in cands)
    assert compoundsForConcept(" Hospital ", recipes, lambda g: []) == []
    assert compoundsForConcept("unknown", recipes, lambda g: []) == []


def test_rank_is_pure_and_deterministic(conn):
    c = Candidate("halemaʻi", 6, ["hale", "maʻi"], "x", {"support": 10})
    first = rank([c])[0].scores["total"]
    assert rank([c])[0].scores["total"] == first
    assert c.scores == {"support": 10}


def test_rank_penalizes_existing_and_long_forms(conn):
    cands = [
        Candidate("halemaʻi", 6, ["hale", "maʻi"], "exists"),
        Candidate("maʻihale", 6, ["maʻi", "hale"], "novel"),
        Candidate("holoholonameakanu", 6, [], "long"),
        Candidate("strap", 6, [], "invalid"),
        Candidate("a", 3, [], "one mora"),
    ]
    ranked = rank(cands, conn)
    forms = [c.form for c in ranked]
    assert forms[0] == "maʻihale" and forms[-1] == "halemaʻi"
    assert forms.index("maʻihale") < forms.index("holoholonameakanu")
    assert ranked[0].scores["novel"] == 1.0 and ranked[-1].scores["exists"] == 1.0
    assert "strap" not in forms and "a" not in forms
