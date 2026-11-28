import json
from collections import Counter
from collections.abc import Iterable
from pathlib import Path

from reo.lexicon.schema import AANO, HAMANI, HEHELE, IOA, KIKINO, Entry, Sense
from reo.ortho import normalize, strip_diacritics
from reo.phon import is_valid_hawaiian, syllabify

SOURCE = "wiktionary"
SKIP_POS = {"character"}

_verb_tag_class = {"transitive": HAMANI, "intransitive": HEHELE, "stative": AANO}


def read_kaikki(path: Path) -> Iterable[dict]:
    """Yield one record per line of the kaikki Wiktionary dump."""
    with open(path, encoding="utf-8") as f:
        for line in f:
            if line.strip():
                yield json.loads(line)


def to_entry(record: dict) -> Entry | None:
    """Turn one kaikki record into an Entry, or None if it is not a usable Hawaiian word."""
    pos = record.get("pos", "")
    if pos in SKIP_POS or record.get("lang_code") != "haw":
        return None
    headword = normalize(record["word"])
    senses = [_to_sense(s) for s in record.get("senses", []) if s.get("glosses")]
    return Entry(
        headword=headword,
        headword_ts=strip_diacritics(headword).lower(),
        syllables=_safe_syllables(headword),
        pos=pos,
        pos_class=_pos_class(pos, senses),
        senses=senses,
        source=SOURCE,
        etymology=record.get("etymology_text"),
        tags=sorted({t for s in senses for t in s.tags}),
        stratum=_stratum(headword),
        source_id=next((s.get("id") for s in record.get("senses", []) if s.get("id")), None),
    )


def _stratum(headword: str) -> str:
    if is_valid_hawaiian(headword):
        return "native"
    if is_valid_hawaiian(headword, allow_niihau=True):
        return "extended"
    return "other"


def _to_sense(sense: dict) -> Sense:
    examples = [e["text"] for e in sense.get("examples", []) if e.get("text")]
    return Sense(gloss="; ".join(sense["glosses"]), tags=sense.get("tags", []), examples=examples)


def _pos_class(pos: str, senses: list[Sense]) -> str | None:
    if pos == "noun":
        return KIKINO
    if pos == "name":
        return IOA
    if pos != "verb":
        return None
    votes = Counter(_verb_tag_class[t] for s in senses for t in s.tags if t in _verb_tag_class)
    return votes.most_common(1)[0][0] if votes else None


def _safe_syllables(headword: str) -> list[str]:
    try:
        return syllabify(headword)
    except ValueError:
        return []


def load_kaikki(path: Path) -> list[Entry]:
    """Load every usable Hawaiian entry from the kaikki dump."""
    entries = (to_entry(r) for r in read_kaikki(path))
    return [e for e in entries if e is not None]
