import json
from collections import Counter
from collections.abc import Iterable
from pathlib import Path

from reo.lexicon.schema import AANO, HAMANI, HEHELE, IOA, KIKINO, Entry, Sense
from reo.ortho import normalize, stripDiacritics
from reo.phon import isValidHawaiian, syllabify

SOURCE = "wiktionary"
SKIP_POS = {"character"}

_verbTagClass = {"transitive": HAMANI, "intransitive": HEHELE, "stative": AANO}


def readKaikki(path: Path) -> Iterable[dict]:
    with open(path, encoding="utf-8") as f:
        for line in f:
            if line.strip():
                yield json.loads(line)


def toEntry(record: dict) -> Entry | None:
    pos = record.get("pos", "")
    if pos in SKIP_POS or record.get("lang_code") != "haw":
        return None
    headword = normalize(record["word"])
    senses = [_toSense(s) for s in record.get("senses", []) if s.get("glosses")]
    return Entry(
        headword=headword,
        headwordTs=stripDiacritics(headword).lower(),
        syllables=_safeSyllables(headword),
        pos=pos,
        posClass=_posClass(pos, senses),
        senses=senses,
        source=SOURCE,
        etymology=record.get("etymology_text"),
        tags=sorted({t for s in senses for t in s.tags}),
        stratum=_stratum(headword),
        sourceId=next((s.get("id") for s in record.get("senses", []) if s.get("id")), None),
    )


def _stratum(headword: str) -> str:
    if isValidHawaiian(headword):
        return "native"
    if isValidHawaiian(headword, allowNiihau=True):
        return "extended"
    return "other"


def _toSense(sense: dict) -> Sense:
    examples = [e["text"] for e in sense.get("examples", []) if e.get("text")]
    return Sense(gloss="; ".join(sense["glosses"]), tags=sense.get("tags", []), examples=examples)


def _posClass(pos: str, senses: list[Sense]) -> str | None:
    if pos == "noun":
        return KIKINO
    if pos == "name":
        return IOA
    if pos != "verb":
        return None
    votes = Counter(_verbTagClass[t] for s in senses for t in s.tags if t in _verbTagClass)
    return votes.most_common(1)[0][0] if votes else None


def _safeSyllables(headword: str) -> list[str]:
    try:
        return syllabify(headword)
    except ValueError:
        return []


def loadKaikki(path: Path) -> list[Entry]:
    entries = (toEntry(r) for r in readKaikki(path))
    return [e for e in entries if e is not None]
