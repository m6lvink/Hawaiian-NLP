# Wehewehe Research

This folder runs the saved recipe and neural models and scores their outputs. It has the scraper, collected dataset, saved models and results. 

## Run

With Python 3.12, from this folder:

```sh
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python predict.py 'Honey bee'
.venv/bin/python predict.py 'Chronic or recurring disease or sickness' --seed 43
.venv/bin/python evaluate.py
```

On Windows -->  `.venv\Scripts\python.exe` instead of `.venv/bin/python`. 
Prediction and scoring run offline after setup. The default model seed is 17; seeds 29 and 43 are also included. `evaluate.py` scores saved predictions and writes `metrics.json`; it does not rerun all model predictions.

## Files

- `pipeline.py`: downloads and parses dictionary entries.
- `predict.py`: generates recipe candidates and displays neural candidates.
- `neural.py`: loads and runs the saved character model.
- `evaluate.py`: calculates accuracy and coverage.
- `utils.py`: shared file-reading and text functions.
- `dataset.json`: all 3,533 collected entries with source information.
- `evaluation.json`: the 226 evaluation questions and reference answers.
- `model_data.json`: recipes, joining rules and both component dictionaries.
- `predictions.json`: saved outputs from both recipe conditions and all three neural runs, including full recipe candidate pools.
- `metrics.json`: measured results.
- `neural_17.pt`, `neural_29.pt`, `neural_43.pt`: saved neural models.
- `requirements.txt`: Python dependency.

To collect the dictionary pages again:

```sh
python3 pipeline.py download
python3 pipeline.py parse
```

## Results

| Method | Candidates for | Correct in top ten |
| --- | ---: | ---: |
| Original dictionary | 58/226 | 0 |
| Expanded dictionary | 76/226 | 1 |
| Neural seed 17 | 226/226 | 0 |
| Neural seed 29 | 226/226 | 0 |
| Neural seed 43 | 226/226 | 1 |

No method has a top-one or top-five exact match. The expanded recipe method ranks `nalo meli` ninth for "Honey bee."

The split was made after earlier data exploration. Dictionary review is not native-speaker validation and exact matching preserves Hawaiian diacritics and spaces. 

The neural models were trained from scratch on 1,842 pairs, with 216 development examples. This folder supports saved-model use & scoring, not the full rebuilding of trainingg.