import csv
import json
import math
from collections import defaultdict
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
TOP_PAIRS = 12
MAX_PER_SIDE = 6


def buildRecipes(tsvPath: Path, outPath: Path, minLangs: int = MIN_LANGS) -> int:
    # worcomal new-all.tsv: concept, lang, word, left, leftGlosses, right, rightGlosses, method
    # support = number of languages in which the SAME (left, right) gloss pair is attested
    pairs: dict[str, dict[tuple[str, str], set[str]]] = defaultdict(lambda: defaultdict(set))
    langs: dict[str, set[str]] = defaultdict(set)
    with open(tsvPath, encoding="utf-8", newline="") as f:
        for row in csv.reader(f, delimiter="\t", quoting=csv.QUOTE_NONE):
            if len(row) < 8:
                continue
            concept, lang = row[0].lower(), row[1]
            lefts = _glosses(row[4])[:MAX_PER_SIDE]
            rights = _glosses(row[6])[:MAX_PER_SIDE]
            for lg in lefts:
                for rg in rights:
                    if (
                        lg != rg
                        and not _selfReference(lg, concept)
                        and not _selfReference(rg, concept)
                    ):
                        pairs[concept][(lg, rg)].add(lang)
            langs[concept].add(lang)
    recipes = {}
    for concept, ls in langs.items():
        if len(ls) < minLangs or not pairs[concept]:
            continue
        top = sorted(pairs[concept].items(), key=lambda kv: -len(kv[1]))[:TOP_PAIRS]
        recipes[concept] = {
            "langs": len(ls),
            "pairs": [[lg, rg, len(ls2)] for (lg, rg), ls2 in top],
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


def _selfReference(gloss: str, concept: str) -> bool:
    # a gloss identical to the whole concept restates it (drop-left artifacts); parts of a
    # multiword concept ("ice" in "ice cream") are legitimate components and are kept
    return gloss == concept


def loadRecipes(path: Path) -> dict:
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def compoundsForConcept(
    concept: str,
    recipes: dict,
    hawaiianFor: Callable[[str], list[str]],
    top: int = TOP_PAIRS,
) -> list[Candidate]:
    # G6: attested cross-lingual (left, right) gloss pairs --> Hawaiian components --> both orders
    concept = concept.strip().lower()
    recipe = recipes.get(concept)
    if not recipe:
        return []
    out: list[Candidate] = []
    for lGloss, rGloss, nLangs in recipe["pairs"][:top]:
        support = float(nLangs)
        for a in hawaiianFor(lGloss):
            for b in hawaiianFor(rGloss):
                why = f"{lGloss}+{rGloss} attested together in {nLangs} languages"
                out.append(
                    Candidate(
                        a + b,
                        6,
                        [a, b],
                        f"{why}: {a} ({lGloss}) + {b} ({rGloss})",
                        {"support": support},
                    )
                )
                out.append(
                    Candidate(
                        b + a,
                        6,
                        [b, a],
                        f"{why}: {b} ({rGloss}) + {a} ({lGloss})",
                        {"support": support},
                    )
                )
    return dedupe([c for c in out if c.valid])


def recipeSupport(recipes: dict, concept: str) -> float:
    r = recipes.get(concept.strip().lower())
    return math.sqrt(sum(p[2] for p in r["pairs"])) if r else 0.0
