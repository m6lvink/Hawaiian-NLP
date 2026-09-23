import sqlite3

from reo.generate.base import Candidate, dedupe
from reo.lexicon import store

MAX_HITS = 8


def extend(conn: sqlite3.Connection, concept: str) -> list[Candidate]:
    # G8: existing entries whose English glosses already cover the concept (revive or extend)
    out: list[Candidate] = []
    words = set(concept.lower().split())
    for e in store.searchGloss(conn, concept, limit=MAX_HITS):
        matched = next((s.gloss for s in e.senses if words & set(_tokens(s.gloss))), None)
        gloss = matched or (e.senses[0].gloss if e.senses else "")
        source = f"{e.source}" + (f" {e.year}" if e.year else "")
        out.append(Candidate(e.headword, 8, [e.headword], f"existing entry ({source}): {gloss}"))
    return dedupe(out)


def _tokens(text: str) -> list[str]:
    return [t.strip("().,;") for t in text.lower().split()]
