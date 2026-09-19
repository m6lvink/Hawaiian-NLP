import re
import sqlite3

from reo.lexicon import store

_split = re.compile(r"[;,]")
_paren = re.compile(r"\s*\(.*?\)")
MAX_HEADWORDS = 4


def headwordsForGloss(conn: sqlite3.Connection, english: str) -> list[str]:
    # Hawaiian headwords whose sense list contains the English word as a whole gloss
    word = english.lower().strip()
    if not word.isalpha():
        return []
    hits: list[str] = []
    for entry in store.searchGloss(conn, f'"{word}"', limit=40):
        if any(_matches(word, s.gloss) for s in entry.senses) and entry.headword not in hits:
            hits.append(entry.headword)
    return hits[:MAX_HEADWORDS]


def _matches(word: str, gloss: str) -> bool:
    for part in _split.split(gloss):
        core = _paren.sub("", part).strip().lower()
        core = re.sub(r"^(to|a|an|the) ", "", core)
        if core == word:
            return True
    return False
