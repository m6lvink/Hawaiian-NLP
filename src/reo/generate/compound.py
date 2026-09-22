import csv
import json
import math
from collections import Counter, defaultdict
from collections.abc import Callable
from pathlib import Path

from reo.generate.base import Candidate, dedupe

STOPWORDS = set(
    """a an the of to in on for and or be is one who he she it they we you i me him her his
    its their our my your this that these those not no yes at by with from as so if than then
    there here what which up down out off singulative plural diminutive augmentative suffix
    prefix der ur are was were been have has had do does did unergative myself yourself
    himself herself itself ourselves yourselves themselves oneself self""".split()
)
MIN_GLOSS_LEN = 3
MIN_LANGS = 2
TOP_COMPONENTS = 6


def buildRecipes(tsvPath: Path, outPath: Path, minLangs: int = MIN_LANGS) -> int:
    # worcomal new-all.tsv: concept, lang, word, left, leftGlosses, right, rightGlosses, method
    left: dict[str, dict[str, set[str]]] = defaultdict(lambda: defaultdict(set))
    right: dict[str, dict[str, set[str]]] = defaultdict(lambda: defaultdict(set))
    langs: dict[str, set[str]] = defaultdict(set)
    with open(tsvPath, encoding="utf-8", newline="") as f:
        for row in csv.reader(f, delimiter="\t", quoting=csv.QUOTE_NONE):
            if len(row) < 8:
                continue
            concept, lang = row[0].lower(), row[1]
            for gloss in _glosses(row[4]):
                left[concept][gloss].add(lang)
            for gloss in _glosses(row[6]):
                right[concept][gloss].add(lang)
            langs[concept].add(lang)
    recipes = {}
    for concept, ls in langs.items():
        if len(ls) < minLangs:
            continue
        recipes[concept] = {
            "langs": len(ls),
            "left": _topCounts(left[concept]),
            "right": _topCounts(right[concept]),
        }
    outPath.parent.mkdir(parents=True, exist_ok=True)
    with open(outPath, "w", encoding="utf-8") as f:
        json.dump(recipes, f, ensure_ascii=False)
    return len(recipes)


def _glosses(field: str) -> list[str]:
    out = []
    for g in field.split(","):
        g = g.strip().lower()
        if len(g) >= MIN_GLOSS_LEN and " " not in g and g not in STOPWORDS and g.isalpha():
            out.append(g)
    return out


def _topCounts(glossLangs: dict[str, set[str]]) -> dict[str, int]:
    counts = Counter({g: len(ls) for g, ls in glossLangs.items()})
    return dict(counts.most_common(TOP_COMPONENTS * 2))


def loadRecipes(path: Path) -> dict:
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def compoundsForConcept(
    concept: str,
    recipes: dict,
    hawaiianFor: Callable[[str], list[str]],
    top: int = TOP_COMPONENTS,
) -> list[Candidate]:
    # G6: cross-lingual compounding recipe --> Hawaiian components --> both orders
    concept = concept.strip().lower()
    recipe = recipes.get(concept)
    if not recipe:
        return []
    lefts = [(g, n) for g, n in recipe["left"].items() if not _selfReference(g, concept)][:top]
    rights = [(g, n) for g, n in recipe["right"].items() if not _selfReference(g, concept)][:top]
    out: list[Candidate] = []
    for lGloss, lCount in lefts:
        for rGloss, rCount in rights:
            if lGloss == rGloss:
                continue
            support = math.sqrt(lCount * rCount)
            for a in hawaiianFor(lGloss):
                for b in hawaiianFor(rGloss):
                    why = (
                        f"{lGloss}+{rGloss} in {lCount}x{rCount} languages: "
                        f"{a} ({lGloss}) + {b} ({rGloss})"
                    )
                    out.append(Candidate(a + b, 6, [a, b], why, {"support": support}))
                    out.append(Candidate(b + a, 6, [b, a], why, {"support": support}))
    return dedupe([c for c in out if c.valid])


def _selfReference(gloss: str, concept: str) -> bool:
    # recipe glosses that restate the concept (from drop-left decompositions) are useless
    return gloss == concept or gloss in concept.split() or (len(gloss) > 3 and gloss in concept)
