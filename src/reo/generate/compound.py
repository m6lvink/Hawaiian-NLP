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


def build_recipes(tsv_path: Path, out_path: Path, min_langs: int = MIN_LANGS) -> int:
    """Save, for each English concept, the gloss pairs other languages combine to name it.

    Reads the worcomal compound table and returns the number of recipes written.
    """
    # worcomal new-all.tsv: concept, lang, word, left, leftGlosses, right, rightGlosses, method
    # support = how many languages use the same (left, right) gloss pair
    pairs: dict[str, dict[tuple[str, str], set[str]]] = defaultdict(lambda: defaultdict(set))
    langs: dict[str, set[str]] = defaultdict(set)
    with open(tsv_path, encoding="utf-8", newline="") as f:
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
                        and not _self_reference(lg, concept)
                        and not _self_reference(rg, concept)
                    ):
                        pairs[concept][(lg, rg)].add(lang)
            langs[concept].add(lang)
    recipes = {}
    for concept, ls in langs.items():
        if len(ls) < min_langs or not pairs[concept]:
            continue
        top = sorted(pairs[concept].items(), key=lambda kv: -len(kv[1]))[:TOP_PAIRS]
        recipes[concept] = {
            "langs": len(ls),
            "pairs": [[lg, rg, len(ls2)] for (lg, rg), ls2 in top],
        }
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(recipes, f, ensure_ascii=False)
    return len(recipes)


def _glosses(field: str) -> list[str]:
    out = []
    for g in field.split(","):
        g = g.strip().lower()
        if len(g) >= MIN_GLOSS_LEN and " " not in g and g not in STOPWORDS and g.isalpha():
            out.append(g)
    return out


def _self_reference(gloss: str, concept: str) -> bool:
    # A gloss identical to the whole concept restates it (drop-left artifacts); parts of a
    # multiword concept ("ice" in "ice cream") are legitimate components and are kept
    return gloss == concept


def load_recipes(path: Path) -> dict:
    """Load the recipes file written by build_recipes()."""
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def compounds_for_concept(
    concept: str,
    recipes: dict,
    hawaiian_for: Callable[[str], list[str]],
    top: int = TOP_PAIRS,
) -> list[Candidate]:
    """Build G6 compound candidates for an English concept.

    Each gloss pair in the recipe is looked up in Hawaiian with hawaiian_for, and both word
    orders are kept.
    """
    concept = concept.strip().lower()
    recipe = recipes.get(concept)
    if not recipe:
        return []
    out: list[Candidate] = []
    for l_gloss, r_gloss, n_langs in recipe["pairs"][:top]:
        support = float(n_langs)
        for a in hawaiian_for(l_gloss):
            for b in hawaiian_for(r_gloss):
                why = f"{l_gloss}+{r_gloss} attested together in {n_langs} languages"
                out.append(
                    Candidate(
                        a + b,
                        6,
                        [a, b],
                        f"{why}: {a} ({l_gloss}) + {b} ({r_gloss})",
                        {"support": support},
                    )
                )
                out.append(
                    Candidate(
                        b + a,
                        6,
                        [b, a],
                        f"{why}: {b} ({r_gloss}) + {a} ({l_gloss})",
                        {"support": support},
                    )
                )
    return dedupe([c for c in out if c.valid])


def recipe_support(recipes: dict, concept: str) -> float:
    """How strongly other languages back a concept's recipe (0.0 when there is none)."""
    r = recipes.get(concept.strip().lower())
    return math.sqrt(sum(p[2] for p in r["pairs"])) if r else 0.0
