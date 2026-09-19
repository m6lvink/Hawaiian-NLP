import json

from reo.lexicon.ingest_kaikki import loadKaikki, toEntry
from reo.lexicon.schema import AANO, HAMANI, KIKINO

NOUN = {
    "pos": "noun",
    "word": "hale",
    "lang_code": "haw",
    "etymology_text": "From Proto-Polynesian *fale.",
    "senses": [{"glosses": ["house", "building"], "tags": [], "examples": [{"text": "ka hale"}]}],
}
VERB = {
    "pos": "verb",
    "word": "ho'omaʻemaʻe",
    "lang_code": "haw",
    "senses": [{"glosses": ["to clean"], "tags": ["transitive"]}],
}
STATIVE = {
    "pos": "verb",
    "word": "maʻemaʻe",
    "lang_code": "haw",
    "senses": [{"glosses": ["clean"], "tags": ["stative"]}],
}
LETTER = {"pos": "character", "word": "A", "lang_code": "haw", "senses": [{"glosses": ["letter"]}]}


def test_noun_entry():
    e = toEntry(NOUN)
    assert e.headword == "hale" and e.headwordTs == "hale"
    assert e.posClass == KIKINO
    assert e.syllables == ["ha", "le"]
    assert e.senses[0].gloss == "house; building"
    assert e.senses[0].examples == ["ka hale"]
    assert "Proto-Polynesian" in e.etymology


def test_verb_class_from_sense_tags_and_okina_normalized():
    assert toEntry(VERB).posClass == HAMANI
    assert toEntry(VERB).headword == "hoʻomaʻemaʻe"
    assert toEntry(STATIVE).posClass == AANO


def test_character_entries_skipped():
    assert toEntry(LETTER) is None


def test_load_kaikki_file(tmp_path):
    path = tmp_path / "k.jsonl"
    path.write_text("\n".join(json.dumps(r) for r in [NOUN, VERB, LETTER]), encoding="utf-8")
    entries = loadKaikki(path)
    assert [e.headword for e in entries] == ["hale", "hoʻomaʻemaʻe"]
