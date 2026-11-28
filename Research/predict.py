import argparse
import itertools
import math
import re
import unicodedata

import torch
from neural import beam_search, load_model
from utils import offline, read_json, root


def norm(text):
    return " ".join(unicodedata.normalize("NFC", text).split()).casefold()



def english_options(text):
    """Split a dictionary definition into the separate English meanings it lists."""
    text = re.sub(r"\([^)]*\)", "", text)
    text = re.sub(r"\b(?:i\.e\.|e\.g\.|cf\.)", "", text, flags=re.I)
    text = re.sub(
        r"\b(?:n|nvi|nvt|vt|vi|vs|adj|adv|v|interj|pron|conj|prep)\.", "", text, flags=re.I
    )
    text = re.sub(r"\b(?:kikino|hamani|hehele|ʻaʻano|aʻano|iʻoa)\s*,?", "", text, flags=re.I)
    options = []
    for part in re.split(r"[;,.\n•]+", text):
        part = norm(part).strip(' :\u2014\u2013-"\u201c\u201d')
        part = re.sub(r"^(?:\d+[) ]+|(?:a|an|the|to)\s+)", "", part)
        if part and part not in options:
            options.append(part)
    return options



def candidate_form(left, right, mechanism):
    """Join two Hawaiian parts with one joining rule, or None if the rule can't apply."""
    method = mechanism["method"]
    if method == "concat":
        return left + right
    if method == "glue":
        return left + mechanism["middle"] + right
    if method == "drop_left" and len(left) > 1:
        return left[:-1] + right
    return None



def predict_english(english, recipes, mechanisms, lexicon):
    """Recipe candidates for an English definition, best first."""
    matched = [concept for concept in english_options(english) if concept in recipes]
    candidates = {}
    for concept in matched:
        recipe = recipes[concept]
        for left_meaning, right_meaning in itertools.product(recipe["left"], recipe["right"]):
            support = math.sqrt(recipe["counts"][left_meaning] * recipe["counts"][right_meaning])
            for left, right in itertools.product(
                lexicon.get(left_meaning, []), lexicon.get(right_meaning, [])
            ):
                for first, second, first_meaning, second_meaning in (
                    (left, right, left_meaning, right_meaning),
                    (right, left, right_meaning, left_meaning),
                ):
                    for mechanism in mechanisms:
                        form = candidate_form(first, second, mechanism)
                        if not form:
                            continue
                        score = support * mechanism["frequency"]
                        candidate = dict(
                            hawaiian=form,
                            components=[first, second],
                            componentMeanings=[first_meaning, second_meaning],
                            concept=concept,
                            method=mechanism["method"],
                            middle=mechanism["middle"],
                            score=score,
                        )
                        if form not in candidates or score > candidates[form]["score"]:
                            candidates[form] = candidate
    ranked = sorted(
        candidates.values(),
        key=lambda item: (-item["score"], item["hawaiian"], item["concept"], item["components"]),
    )
    return dict(
        predictions=ranked[:10],
        candidateCount=len(candidates),
        matchedConcepts=matched,
        failureReason=None
        if ranked
        else "noMatchingRecipe"
        if not matched
        else "missingComponentTranslations",
    ), sorted(candidates)



def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("english")
    parser.add_argument("--seed", type=int, choices=(17, 29, 43), default=17)
    args = parser.parse_args()
    offline()
    torch.set_num_threads(4)
    print("English:", args.english)
    print("\nRecipe candidates:")
    data = read_json(root / "model_data.json")
    recipes = data["recipes"]
    mechanisms = data["mechanisms"]
    lexicon = data["expandedLexicon"]
    output, _ = predict_english(args.english, recipes, mechanisms, lexicon)
    for index, item in enumerate(output["predictions"], 1):
        print(f"{index}. {item['hawaiian']} ({' + '.join(item['componentMeanings'])})")
    if not output["predictions"]:
        print(output["failureReason"])
    model, checkpoint = load_model(root / f"neural_{args.seed}.pt", "cpu")
    print(f"\nNeural candidates (seed {args.seed}):")
    for index, item in enumerate(
        beam_search(
            model, args.english, checkpoint["inputVocab"], checkpoint["outputVocab"], "cpu"
        ),
        1,
    ):
        print(f"{index}. {item['hawaiian']}")
    print("\nThese are experimental candidates, not approved Hawaiian terms.")



if __name__ == "__main__":
    main()
