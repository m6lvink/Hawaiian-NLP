import re
import sqlite3

from reo.lexicon import store

_split = re.compile(r"[;,]")
_paren = re.compile(r"\s*\(.*?\)")
MAX_HEADWORDS = 4


def headwords_for_gloss(conn: sqlite3.Connection, english: str) -> list[str]:
    """Hawaiian headwords that have the English word as a whole gloss (at most four)."""
    word = english.lower().strip()
    if not word:
        return []
    hits: list[str] = []
    for entry in store.search_gloss(conn, word, limit=40):
        if any(_matches(word, s.gloss) for s in entry.senses) and entry.headword not in hits:
            hits.append(entry.headword)
    return hits[:MAX_HEADWORDS]


def _matches(word: str, gloss: str) -> bool:
    for part in _split.split(gloss):
        core = _paren.sub("", part).strip().lower()
        core = re.sub(r"^(?:(?:to|be|a|an|the)\s+)+", "", core)
        if core == word:
            return True
    return False
