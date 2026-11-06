from pathlib import Path

import pytest

from reo.generate.affix import affix, uncausative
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


def test_ppn_glottal_is_lost_and_vowels_contract():
    assert "akua" in forms(reflex("*qatua", "ppn"))
    assert "akua" in forms(reflex("*ʻatua", "ppn"))
    assert "kāne" in forms(reflex("*taqane", "ppn"))


def test_reflex_unknown_language():
    with pytest.raises(ValueError):
        reflex("tangata", "xx")


def test_loan_from_spelling_ignores_non_letters():
    assert fromSpelling("") == []
    assert forms(fromSpelling("x-ray")) == forms(fromSpelling("xray"))
    assert fromSpelling("o'clock")


def test_blend_degenerate_inputs():
    same = blend("hale", "hale")
    assert same and all(c.valid for c in same)
    assert blend("ka", "ka") == []


def test_reflex_rationale_distinguishes_unchanged_from_borrowed():
    pounamu = {c.form: c for c in reflex("pounamu", "mi")}["pounamu"]
    assert "unchanged" in pounamu.rationale
    kupu = {c.form: c for c in reflex("kupu", "mi")}
    assert "borrowed unchanged" in kupu["kupu"].rationale
    assert "reflex" in kupu["ʻupu"].rationale


def test_tongan_h_and_rarotongan_okina_are_ambiguous():
    assert {"hina", "ina"} <= set(forms(reflex("hina", "to")))
    assert "wahine" in forms(reflex("vaʻine", "rar"))


def test_reflex_ambiguity_is_capped():
    assert len(reflex("taʻataʻataʻataʻataʻa", "ty")) <= 17


def test_blend_respects_syllable_bounds_after_elision():
    assert "kai" not in forms(blend("ka", "ai"))
    for c in blend("hoʻomākaukau", "holoholona"):
        assert 2 <= c.syllableCount <= 4


def test_causative_allomorphy():
    assert "hoʻāla" in forms(affix("ala"))
    assert "hoʻēmi" in forms(affix("emi"))
    assert "hōʻike" in forms(affix("ʻike"))
    assert "hoʻā" in forms(affix("ʻā"))
    assert "hoʻoʻike" not in forms(affix("ʻike"))
    assert "hoʻopaʻapūhia" in forms(affix("paʻapū"))


def test_passive_is_a_separate_particle():
    out = forms(affix("ʻike"))
    assert "ʻike ʻia" in out and "ʻikeʻia" not in out


def test_reduplication_handles_prefix_and_cv():
    out = forms(reduplicate("hoʻomākaukau"))
    assert "hoʻomākaukaukaukau" not in out and all("hoʻohoʻo" not in f for f in out)
    assert "papau" in forms(reduplicate("pau"))


def test_loan_alternatives_and_stress(tmp_path):
    assert "hipa" in forms(fromSpelling("ship")) or "kipa" in forms(fromSpelling("ship"))
    assert "kepa" in forms(fromSpelling("chef")) or "kewa" in forms(fromSpelling("chef"))
    cmu = {"rabbit": [["R", "AE1", "B", "AH0", "T"]], "ship": [["SH", "IH1", "P"]]}
    assert "lāpaki" in forms(fromPronunciation("rabbit", cmu))
    assert "hipa" in forms(fromPronunciation("ship", cmu))


def test_reduplication_inverts_causative_allomorph():
    out = forms(reduplicate("hoʻāla"))
    assert "hoʻālaala" in out and "hoʻālaāla" not in out


def test_loan_pronunciations_are_capped_separately():
    cmu = {
        "oxygen": [
            ["AA1", "K", "S", "AH0", "JH", "AH0", "N"],
            ["AA1", "K", "S", "IH0", "JH", "AH0", "N"],
        ]
    }
    assert {"ʻokikana", "ʻokikene"} <= set(forms(fromPronunciation("oxygen", cmu)))


def test_loan_keeps_niihau_consonants_as_flagged_variants():
    byForm = {c.form: c for c in fromSpelling("tannic")}
    assert "kanika" in byForm and not byForm["kanika"].niihau
    assert byForm["tanika"].valid and byForm["tanika"].niihau
    assert all(c.valid for c in fromSpelling("tannic"))
    cmu = {"tannic": [["T", "AE1", "N", "IH0", "K"]]}
    assert "tanika" in forms(fromPronunciation("tannic", cmu))


@pytest.mark.parametrize("base", ["ala", "emi", "ʻike", "ʻā", "ā", "āla", "maʻemaʻe"])
def test_uncausative_round_trips(base):
    for form in affix(base):
        if form.rationale == f"causative of {base}":
            assert base in uncausative(form.form)


def test_uncausative_rejects_bare_prefix_entries():
    assert uncausative("hōʻ-") == []
    assert uncausative("hōkū") == [] and uncausative("hoʻi") == []


def test_loan_budget_covers_each_substitution_once():
    # default first, then one form per single substitution, before any pair takes budget
    cmu = {"hospital": [["HH", "AA1", "S", "P", "IH0", "T", "AH0", "L"]]}
    out = set(forms(fromPronunciation("hospital", cmu)))
    singles = {"hakapikala", "hokapikala", "hahapikala", "hasapikala", "hakapitala", "hakapikela"}
    assert singles <= out
    assert "hohapikala" in out


def test_loan_extension_never_evicts_classic_forms():
    # statistics has more single substitutions than one budget holds; the classic stream
    # (final s -> h) must survive the extended-alphabet stream
    assert "kakikikaha" in forms(fromSpelling("statistics"))
    cmu = {"statistics": [["S", "T", "AH0", "T", "IH1", "S", "T", "IH0", "K", "S"]]}
    assert "kakikikaha" in forms(fromPronunciation("statistics", cmu))
