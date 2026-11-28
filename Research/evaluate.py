import argparse
from collections import Counter
from statistics import mean, pstdev

from utils import normalize, offline, read_json, root, write_json


def edit_distance(first, second):
    """Levenshtein distance between two strings."""
    previous = list(range(len(second) + 1))
    for row_index, first_char in enumerate(first, 1):
        current = [row_index]
        for column_index, second_char in enumerate(second, 1):
            current.append(
                min(
                    current[-1] + 1,
                    previous[column_index] + 1,
                    previous[column_index - 1] + (first_char != second_char),
                )
            )
        previous = current
    return previous[-1]


def score_rows(labels, outputs, pools=None):
    """Score one method's predictions against the reference words.

    Returns a summary (coverage, top 1/5/10 hits, character error rate, candidate recall)
    and the per-entry details.
    """
    by_id = {row["entryId"]: row for row in outputs}
    if len(by_id) != len(outputs):
        raise ValueError("Duplicate predictions")
    hits = {str(rank): 0 for rank in (1, 5, 10)}
    covered, errors, characters, covered_errors, covered_characters, oracle = 0, 0, 0, 0, 0, 0
    failures = Counter()
    details = []
    for row in labels:
        predictions = by_id[row["entryId"]]["predictions"]
        target = normalize(row["hawaiian"])
        forms = [normalize(item["hawaiian"]) for item in predictions]
        rank = next((index + 1 for index, word in enumerate(forms) if word == target), None)
        for cutoff in hits:
            hits[cutoff] += bool(rank and rank <= int(cutoff))
        covered += bool(forms)
        error = edit_distance(forms[0] if forms else "", target)
        errors += error
        characters += len(target)
        if forms:
            covered_errors += error
            covered_characters += len(target)
        else:
            failures[by_id[row["entryId"]].get("failureReason") or "noCandidate"] += 1
        in_pool = (
            any(normalize(word) == target for word in pools[row["entryId"]])
            if pools is not None
            else None
        )
        oracle += bool(in_pool)
        details.append(
            dict(
                entryId=row["entryId"],
                target=row["hawaiian"],
                rank=rank,
                topCandidate=predictions[0] if predictions else None,
                failureReason=by_id[row["entryId"]].get("failureReason"),
                status=(
                    "correct"
                    if rank
                    else "incorrect"
                    if forms
                    else "predictionFailed"
                    if by_id[row["entryId"]].get("failureReason") == "noCompletedSequence"
                    else "unsupported"
                ),
                inCandidatePool=in_pool,
                editDistance=error,
            )
        )
    return dict(
        entries=len(labels),
        covered=covered,
        coverage=covered / len(labels) if labels else None,
        hits=hits,
        overallAccuracy={
            key: value / len(labels) if labels else None for key, value in hits.items()
        },
        coveredAccuracy={key: value / covered if covered else None for key, value in hits.items()},
        characterErrorRate=errors / characters if characters else None,
        coveredCharacterErrorRate=(
            covered_errors / covered_characters if covered_characters else None
        ),
        missingPredictionPolicy="Empty string for overall character error rate",
        failureReasons=dict(failures),
        candidateRecall=oracle / len(labels) if pools is not None and labels else None,
        candidateRecallCount=oracle if pools is not None else None,
    ), details


def evaluate():
    """Score every saved method and write metrics.json."""
    offline()
    labels = read_json(root / "evaluation.json")["labels"]
    saved = read_json(root / "predictions.json")
    expected_ids = {row["entryId"] for row in labels}
    summaries, details = {}, {}
    for name in ("recipe_original", "recipe_expanded", "neural_17", "neural_29", "neural_43"):
        outputs = saved["methods"][name]
        if {row["entryId"] for row in outputs} != expected_ids:
            raise ValueError(f"Prediction records differ for {name}")
        pools = (
            {row["entryId"]: row["forms"] for row in saved["candidatePools"][name]}
            if name.startswith("recipe")
            else None
        )
        summaries[name], details[name] = score_rows(labels, outputs, pools)
        summaries[name]["byWordCount"] = {}
        for group in ("single", "multiple"):
            subset = [row for row in labels if (" " in row["hawaiian"]) == (group == "multiple")]
            summaries[name]["byWordCount"][group] = score_rows(subset, outputs, pools)[0]
    summaries["neuralMean"] = dict(
        overallAccuracy={
            str(rank): mean(
                summaries[f"neural_{seed}"]["overallAccuracy"][str(rank)] for seed in (17, 29, 43)
            )
            for rank in (1, 5, 10)
        },
        characterErrorRate=mean(
            summaries[f"neural_{seed}"]["characterErrorRate"] for seed in (17, 29, 43)
        ),
        characterErrorRateStd=pstdev(
            summaries[f"neural_{seed}"]["characterErrorRate"] for seed in (17, 29, 43)
        ),
        seedSelection="All three reported; no test-based seed selection",
    )
    write_json(root / "metrics.json", summaries)
    print(
        {
            key: {"covered": value.get("covered"), "hits": value.get("hits")}
            for key, value in summaries.items()
        }
    )


if __name__ == "__main__":
    argparse.ArgumentParser().parse_args()
    evaluate()
