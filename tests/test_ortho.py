from reo.ortho import OKINA, hasDiacritics, isTraditional, normalize, stripDiacritics


def test_normalize_maps_apostrophe_variants_to_okina():
    for variant in ["'", "‘", "’", "ʼ", "`"]:
        assert normalize(f"{variant}okina") == f"{OKINA}okina"


def test_normalize_composes_decomposed_kahako():
    decomposed = "ā"
    assert normalize(decomposed) == "ā"


def test_normalize_lower_option():
    assert normalize("Hawai'i", lower=True) == f"hawai{OKINA}i"


def test_strip_diacritics_gives_traditional_spelling():
    assert stripDiacritics("ʻŌlelo Hawaiʻi") == "Olelo Hawaii"
    assert stripDiacritics("kāneʻohe") == "kaneohe"


def test_has_diacritics_and_is_traditional():
    assert hasDiacritics("ʻāina")
    assert not hasDiacritics("aina")
    assert isTraditional("Ke Akua")
