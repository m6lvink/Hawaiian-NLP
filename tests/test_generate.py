from pathlib import Path

import pytest

from reo.generate.affix import affix
from reo.generate.blend import blend, compound
from reo.generate.loan import fromPronunciation, fromSpelling, loadCmudict
from reo.generate.polynesian import reflex
from reo.generate.redup import reduplicate

CMUDICT = Path(__file__).resolve().parents[1] / "data" / "raw" / "cmudict.dict"


def forms(cands):
    return [c.form for c in cands]


def test_reduplication_patterns():
    assert "ulialia" in forms(reduplicate("ulia"))
    assert "hohoki" in forms(reduplicate("hoki"))
    assert "monamona" in forms(reduplicate("momona"))
    assert "holoholo" in forms(reduplicate("holo"))
    assert all(c.valid for c in reduplicate("ulia"))


def test_affixation_matches_committee_examples():
    out = forms(affix("paʻapū"))
    assert "paʻapūhia" in out and "hoʻopaʻapūhia" in out
    assert "koina" in forms(affix("koi"))
    assert "pākuʻina" in forms(affix("pākuʻi"))


def test_blend_matches_committee_examples():
    assert "lāhulu" in forms(blend("lāhui", "hulu"))
    assert "ikehu" in forms(blend("ika", "ehu"))
    assert "moʻolako" in forms(blend("moʻolelo", "lako"))
    assert all(c.valid for c in blend("lāhui", "hulu"))


def test_compound_both_orders():
    assert forms(compound("hale", "maʻi")) == ["halemaʻi", "maʻihale"]


@pytest.mark.parametrize(
    "lang,word,expected",
    [
        ("mi", "tangata", "kanaka"),
        ("mi", "whare", "hale"),
        ("mi", "rangi", "lani"),
        ("mi", "tōtā", "kōkā"),
        ("ty", "haʻuti", "haʻuki"),
        ("ty", "naʻinaʻi", "naʻinaʻi"),
        ("sm", "tagata", "kanaka"),
        ("sm", "fale", "hale"),
        ("to", "liliu", "liliu"),
        ("to", "fale", "hale"),
        ("ppn", "*fale", "hale"),
        ("ppn", "*taŋata", "kanaka"),
        ("rar", "maʻata", "maʻaka"),
    ],
)
def test_regular_reflexes(lang, word, expected):
    assert expected in forms(reflex(word, lang))


def test_tahitian_okina_is_ambiguous():
    out = forms(reflex("taʻata", "ty"))
    assert "kaʻaka" in out and "kanaka" in out


def test_loan_from_spelling():
    assert "kanika" in forms(fromSpelling("tannic"))
    assert "nilona" in forms(fromSpelling("nylon"))
    assert "ʻokikene" in forms(fromSpelling("oxygen"))
    assert all(c.valid for c in fromSpelling("oxygen"))


@pytest.mark.skipif(not CMUDICT.exists(), reason="cmudict not downloaded")
def test_loan_from_pronunciation():
    cmu = loadCmudict(CMUDICT)
    out = forms(fromPronunciation("nylon", cmu))
    assert "nailona" in out and "naelona" in out
    assert "ʻokikana" in forms(fromPronunciation("oxygen", cmu))
    assert all(c.valid for c in fromPronunciation("hospital", cmu))


def test_ppn_glottal_q_is_lost():
    assert "aa" in forms(reflex("*qaqa", "ppn"))
    assert "akua" in forms(reflex("*qatua", "ppn"))


def test_reflex_unknown_language():
    with pytest.raises(ValueError):
        reflex("tangata", "xx")


def test_loan_from_spelling_ignores_non_letters():
    assert fromSpelling("") == []
    assert forms(fromSpelling("x-ray")) == forms(fromSpelling("xray"))
    assert fromSpelling("o'clock")


def test_blend_degenerate_inputs():
    assert blend("ka", "ka") == [] or all(c.valid for c in blend("ka", "ka"))
    assert all(c.valid for c in blend("hale", "hale"))
