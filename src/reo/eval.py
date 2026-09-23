import csv
import sqlite3
from collections import defaultdict
from pathlib import Path

from reo.generate.affix import affix
from reo.generate.base import Candidate
from reo.generate.blend import blend
from reo.generate.compound import compoundsForConcept
from reo.generate.loan import fromPronunciation, fromSpelling
from reo.generate.polynesian import reflex
from reo.generate.rank import rank
from reo.generate.redup import reduplicate
from reo.ortho import normalize
from reo.search.glosses import headwordsForGloss

KS = (1, 5, 20)
# this is a development set: the committee's published examples also appear in rules and
# tests, so hit@k here measures coverage of the mechanisms, not held-out accuracy


def readCases(path: Path) -> list[dict]:
    # columns: concept, guideline, expected, inputs (space separated seeds / lang:word pairs)
    with open(path, encoding="utf-8", newline="") as f:
        return [row for row in csv.DictReader(f) if row.get("expected")]


def candidatesFor(
    case: dict, conn: sqlite3.Connection, recipes: dict, cmu: dict
) -> list[Candidate]:
    g = int(case["guideline"])
    inputs = case.get("inputs", "").split()
    cands: list[Candidate] = []
    if g == 3:
        cands = [c for w in inputs for c in reduplicate(w)]
    elif g == 4:
        cands = [c for w in inputs for c in affix(w)]
    elif g == 6:
        cands = compoundsForConcept(case["concept"], recipes, lambda x: headwordsForGloss(conn, x))
    elif g == 7 and len(inputs) == 2:
        cands = blend(inputs[0], inputs[1])
    elif g == 9:
        pairs = [i.split(":", 1) for i in inputs if ":" in i]
        cands = [c for lang, word in pairs for c in reflex(word, lang)]
    elif g == 10:
        cands = fromSpelling(case["concept"]) + fromPronunciation(case["concept"], cmu)
    return rank(cands, conn)


def hitRank(expected: str, ranked: list[Candidate]) -> int | None:
    target = normalize(expected, lower=True)
    for i, c in enumerate(ranked, 1):
        if c.form == target:
            return i
    return None


def summarize(results: list[tuple[int, int | None]]) -> dict[int, dict[str, float]]:
    byGuideline: dict[int, list[int | None]] = defaultdict(list)
    for g, r in results:
        byGuideline[g].append(r)
    out: dict[int, dict[str, float]] = {}
    for g, ranks in sorted(byGuideline.items()):
        n = len(ranks)
        out[g] = {f"hit@{k}": sum(1 for r in ranks if r is not None and r <= k) / n for k in KS}
        out[g]["n"] = n
    return out
