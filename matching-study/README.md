# Matching study

## Results

226 evaluation entries:

| Lookup | With candidates | Top 1 | Top 5 | Top 10 | No recipe | Missing Hawaiian parts | Rejected by rule |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Exact | 76 | 0 | 0 | 1 | 126 | 24 | 0 |
| Similar | 136 | 0 | 0 | 1 | 39 | 51 | 0 |
| Strict | 76 | 0 | 0 | 1 | 39 | 24 | 87 |

The one top ten answer is `nalo meli` for "Honey bee" (rank 9) in all three. None of the 60 extra entries from the similar lookup has the right answer anywhere in its candidates.

121 development definitions with no exact recipe: 56 matched something related but different, 29 unrelated, 1 unclear, 0 equivalent, 35 matched nothing. Example: "Pulmonary vein" goes to `jugular vein`.

Good matches do exist but are rare. In 150 randomly ordered training matches there was 1 (about 0.1% to 3.7%), and 3 more in 150 high-similarity ones. The strict rule rejects all 4, and all 763 similar matches in training and development, so it works out the same as turning the similar lookup off.

## Files

- `results/evaluation_entries.csv`: every evaluation entry with its reference, matched recipe, top candidate and rank for each lookup
- `results/development_review.csv`: the 121 development definitions with my label and note
- `results/retention_sample.csv`, `results/good_matches.csv`: the 247 sampled training matches and the 4 good ones
- `results/coverage.csv`, `results/population.csv`, `results/controls.csv`: the counts above, plus 12 made-up pairs for the rule
- `results/predictions.json`: top ten candidates per entry
- `reviews/`: the labels the tables are built from
- `data/`: recipes, joining rules, lexicon and the three splits
- `recipes.py`, `lookup.py`, `rule.py`, `run.py`: the code

## Run

```sh
uv run python run.py
```

From this folder, after `uv sync` at the top of the repo. Only the standard library is used. Takes about 20 seconds and rewrites `results/`.

## Limits

- Labels are English only. No Hawaiian speaker has checked them.
- I rechecked the 86 development matches and the 4 good ones (`checked` in `reviews/`). The rest of the sample has had one pass.
- The 226 entries were already used in October, so this is not a fresh test.
- The rule also rejects plain synonyms like automobile and car (`controls.csv`).
