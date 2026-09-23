import sqlite3

from reo.generate.base import Candidate, dedupe
from reo.search.exists import lookup

WEIGHTS = {"guideline": 0.35, "length": 0.25, "novel": 0.2, "support": 0.1, "prior": 0.1}
IDEAL_SYLLABLES = 3
SUPPORT_SCALE = 10.0


def rank(candidates: list[Candidate], conn: sqlite3.Connection | None = None) -> list[Candidate]:
    # pure: returns new scored candidates; raw features (e.g. support) are never overwritten
    scored: list[Candidate] = []
    for c in dedupe([c for c in candidates if c.valid]):
        s = {
            "guideline": (11 - c.guideline) / 10,
            "length": 1 / (1 + max(0, c.syllableCount - IDEAL_SYLLABLES)),
            "novel": 1.0,
            "supportScore": min(1.0, c.scores.get("support", 0.0) / SUPPORT_SCALE),
            "prior": c.scores.get("prior", 1.0),
        }
        if conn is not None:
            report = lookup(conn, c.form, nearMiss=False)
            s["exists"] = 1.0 if report.exact else 0.0
            s["collides"] = 1.0 if report.sameSpellingTs else 0.0
            s["novel"] = 0.0 if report.exact else (0.5 if report.sameSpellingTs else 1.0)
            s["corpus"] = float(report.corpusCount)
        s["total"] = (
            WEIGHTS["guideline"] * s["guideline"]
            + WEIGHTS["length"] * s["length"]
            + WEIGHTS["novel"] * s["novel"]
            + WEIGHTS["support"] * s["supportScore"]
            + WEIGHTS["prior"] * s["prior"]
        )
        scored.append(c.withScores(s))
    # deterministic tie-break: score, then shorter, then alphabetical
    return sorted(scored, key=lambda c: (-c.scores["total"], len(c.form), c.form))
