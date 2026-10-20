import argparse
from collections import Counter
from statistics import mean, pstdev

from utils import normalize, offline, readJson, root, writeJson


def editDistance(first, second):
    previous = list(range(len(second) + 1))
    for rowIndex, firstChar in enumerate(first, 1):
        current = [rowIndex]
        for columnIndex, secondChar in enumerate(second, 1):
            current.append(
                min(
                    current[-1] + 1,
                    previous[columnIndex] + 1,
                    previous[columnIndex - 1] + (firstChar != secondChar),
                )
            )
        previous = current
    return previous[-1]


def scoreRows(labels, outputs, pools=None):
    byId = {row["entryId"]: row for row in outputs}
    if len(byId) != len(outputs):
        raise ValueError("Duplicate predictions")
    hits = {str(rank): 0 for rank in (1, 5, 10)}
    covered, errors, characters, coveredErrors, coveredCharacters, oracle = 0, 0, 0, 0, 0, 0
    failures = Counter()
    details = []
    for row in labels:
        predictions = byId[row["entryId"]]["predictions"]
        target = normalize(row["hawaiian"])
        forms = [normalize(item["hawaiian"]) for item in predictions]
        rank = next((index + 1 for index, word in enumerate(forms) if word == target), None)
        for cutoff in hits:
            hits[cutoff] += bool(rank and rank <= int(cutoff))
        covered += bool(forms)
        error = editDistance(forms[0] if forms else "", target)
        errors += error
        characters += len(target)
        if forms:
            coveredErrors += error
            coveredCharacters += len(target)
        else:
            failures[byId[row["entryId"]].get("failureReason") or "noCandidate"] += 1
        inPool = (
            any(normalize(word) == target for word in pools[row["entryId"]])
            if pools is not None
            else None
        )
        oracle += bool(inPool)
        details.append(
            dict(
                entryId=row["entryId"],
                target=row["hawaiian"],
                rank=rank,
                topCandidate=predictions[0] if predictions else None,
                failureReason=byId[row["entryId"]].get("failureReason"),
                status=(
                    "correct"
                    if rank
                    else "incorrect"
                    if forms
                    else "predictionFailed"
                    if byId[row["entryId"]].get("failureReason") == "noCompletedSequence"
                    else "unsupported"
                ),
                inCandidatePool=inPool,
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
        coveredCharacterErrorRate=coveredErrors / coveredCharacters if coveredCharacters else None,
        missingPredictionPolicy="Empty string for overall character error rate",
        failureReasons=dict(failures),
        candidateRecall=oracle / len(labels) if pools is not None and labels else None,
        candidateRecallCount=oracle if pools is not None else None,
    ), details


def evaluate():
    offline()
    labels = readJson(root / "evaluation.json")["labels"]
    saved = readJson(root / "predictions.json")
    expectedIds = {row["entryId"] for row in labels}
    summaries, details = {}, {}
    for name in ("recipe_original", "recipe_expanded", "neural_17", "neural_29", "neural_43"):
        outputs = saved["methods"][name]
        if {row["entryId"] for row in outputs} != expectedIds:
            raise ValueError(f"Prediction records differ for {name}")
        pools = (
            {row["entryId"]: row["forms"] for row in saved["candidatePools"][name]}
            if name.startswith("recipe")
            else None
        )
        summaries[name], details[name] = scoreRows(labels, outputs, pools)
        summaries[name]["byWordCount"] = {}
        for group in ("single", "multiple"):
            subset = [row for row in labels if (" " in row["hawaiian"]) == (group == "multiple")]
            summaries[name]["byWordCount"][group] = scoreRows(subset, outputs, pools)[0]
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
    writeJson(root / "metrics.json", summaries)
    print(
        {
            key: {"covered": value.get("covered"), "hits": value.get("hits")}
            for key, value in summaries.items()
        }
    )


if __name__ == "__main__":
    argparse.ArgumentParser().parse_args()
    evaluate()
