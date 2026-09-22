import sqlite3

from reo.generate.base import Candidate, dedupe
from reo.search.exists import lookup

WEIGHTS = {"guideline": 0.4, "length": 0.3, "novel": 0.2, "support": 0.1}
IDEAL_SYLLABLES = 3


def rank(candidates: list[Candidate], conn: sqlite3.Connection | None = None) -> list[Candidate]:
    scored: list[Candidate] = []
    for c in dedupe([c for c in candidates if c.valid]):
        c.scores["guideline"] = (11 - c.guideline) / 10
        c.scores["length"] = 1 / (1 + max(0, c.syllableCount - IDEAL_SYLLABLES))
        c.scores["novel"] = 1.0
        if conn is not None:
            report = lookup(conn, c.form, nearMiss=False)
            c.scores["novel"] = 0.0 if report.found else 1.0
            c.scores["corpus"] = float(report.corpusCount)
        support = c.scores.get("support", 0.0)
        c.scores["support"] = min(1.0, support / 10)
        c.scores["total"] = sum(WEIGHTS[k] * c.scores[k] for k in WEIGHTS)
        scored.append(c)
    return sorted(scored, key=lambda c: c.scores["total"], reverse=True)
