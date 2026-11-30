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

## Overlap check

`overlap.py` checks whether the 226 evaluation entries show up in anything the lookups use (`results/overlap.csv`).

- The recipes come from 215 languages and Hawaiian is not one of them, so no recipe can carry an evaluation answer.
- No evaluation answer is also a training or development answer, and none is stored whole in the lexicon.
- 11 evaluation definitions also appear in training or development, each with a different Hawaiian word. Example: "Bathroom" is `lumi ʻauʻau` here and `lumi hoʻopaupilikia` in training. None of the 11 is the `nalo meli` hit, so the overlap did not help any score.

## Oracle check

`oracle.py` gives the generator the right parts for each answer and checks where the answer lands (`results/oracle.csv`).

| Given the right parts | Top 1 | Top 10 |
| --- | ---: | ---: |
| Every sense of both parts | 4 | 18 |
| Best-fitting sense of each part (upper bound) | 8 | 42 |

- Only 47 of the 226 answers can be written as two lexicon words joined by one of the joining rules. The other 179 are single words, three or more words, or need a word the lexicon doesn't have, so this method can't build them whatever recipe it gets.
- For those 47, the right recipe puts the answer in the top ten 18 to 42 times, against 1 top ten answer from the real lookups. Building the word mostly works once the recipe is right. Finding the recipe, and a lexicon missing parts, are where it fails.

## Files

- `results/evaluation_entries.csv`: every evaluation entry with its reference, matched recipe, top candidate and rank for each lookup
- `results/development_review.csv`: the 121 development definitions with my label and note
- `results/retention_sample.csv`, `results/good_matches.csv`: the 247 sampled training matches and the 4 good ones
- `results/coverage.csv`, `results/population.csv`, `results/controls.csv`: the counts above, plus 12 made-up pairs for the rule
- `results/predictions.json`: top ten candidates per entry
- `results/overlap.csv`, `results/oracle.csv`: the two checks above, one row per evaluation entry
- `reviews/`: the labels the tables are built from
- `data/`: recipes, joining rules, lexicon and the three splits
- `recipes.py`, `lookup.py`, `rule.py`, `run.py`, `overlap.py`, `oracle.py`: the code

## Run

```sh
uv run python run.py
uv run python overlap.py
uv run python oracle.py
```

From this folder, after `uv sync` at the top of the repo. Only the standard library is used. `run.py` takes about 20 seconds and rewrites `results/`; the two checks take a few seconds each.

## Limits

- Labels are English only. No Hawaiian speaker has checked them.
- I rechecked the 86 development matches and the 4 good ones (`checked` in `reviews/`). The rest of the sample has had one pass.
- The 226 entries were already used in October, so this is not a fresh test.
- The rule also rejects plain synonyms like automobile and car (`controls.csv`).
- The oracle splits answers by spelling only, so a few splits are coincidences (`kepela` as ke + pela). Candidates with equal scores are ordered alphabetically, which moves some ranks.
