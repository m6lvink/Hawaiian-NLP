# Hawaiian-NLP

A lexicon and word-coining toolkit for ʻōlelo Hawaiʻi, built for the Hawaiian Lexicon
Committee (Kōmike Huaʻōlelo) as a SCIPE CI-REO research project at UH Hilo.

The committee coins new Hawaiian words and publishes them in Māmaka Kaiao. Two parts of
that work are slow by hand: checking whether a word or concept already exists across
every dictionary, and producing a first set of candidate forms to discuss. This package
does both, following the committee's own published guidelines for creating new words.
Every output is a discussion aid for the committee, never a final word. Generated forms
are heuristic transformations, not attested derivations, until a speaker has judged them.

## What it does

- Normalizes Hawaiian orthography (ʻokina variants, kahakō) and strips modern spelling
  to traditional spelling. Restoring diacritics (traditional to modern) is a separate,
  already published model and is not duplicated here.
- Syllabifies words and checks them against Hawaiian phonotactics. The check uses the
  modern 13-letter alphabet; Niʻihau `t` and `s` are accepted only with `allowNiihau=True`.
- Builds a single searchable lexicon from the indexed open sources (the English Wiktionary
  extract for Hawaiian, HawCorpus frequency data) with room for further dictionaries. A
  miss means "not found in the indexed sources", not "does not exist": Pukui-Elbert and
  Māmaka Kaiao are not indexed until an export is obtained.
- Answers "does this already exist?" with exact, diacritic-insensitive, near-miss, and
  base-form (affix and reduplication) lookups, plus corpus counts and English gloss search.
- Generates candidate words by guideline:
  - G3 reduplication (ulia to ulialia)
  - G4 affixation (paʻapū to hoʻopaʻapūhia)
  - G6 compounding, using cross-lingual compounding recipes from Wu and Yarowsky 2018
    (how 329 languages build a word for the same concept)
  - G7 blends with shortening (lāhui + hulu to lāhulu)
  - G8 meaning extension: existing entries whose glosses already cover the concept
  - G9 rule-based Hawaiian reflex candidates of Māori, Tahitian, Samoan, Tongan,
    Rarotongan and Proto-Polynesian words (tangata to kanaka). These are surface sound
    correspondences with ambiguity fan-out, not a cognate-set reconstruction; irregular
    cognates (Māori whenua vs Hawaiian honua) are missed
  - G10 Hawaiianized loanwords from spelling and from pronunciation (oxygen to ʻokikene)
- Ranks candidates by guideline preference, length, novelty, and recipe support, and
  flags forms that already exist.
- Scores the generators against the committee's own published coinages
  (`data/eval/committee-examples.csv`) with hit@k per guideline. This is a development
  set: the same examples informed the rules, so it measures mechanism coverage, not
  held-out accuracy. A blinded, committee-rated set is planned once dictionary access
  is arranged.

## Setup

Requires Python 3.12 and [uv](https://docs.astral.sh/uv/).

```
uv sync --group dev
uv run pytest
```

If `data/build/reo.db` and `data/build/recipes.json` are already present, the lookup and
generation commands can use those saved resources directly. `data/raw/cmudict.dict`
adds pronunciation-based loanwords and is required by `reo eval`. Rebuilding is optional.

For a fresh resource build, download the open data into `data/raw/` (see
`docs/data-sources.md` for licenses):

```
mkdir -p data/raw && cd data/raw
curl -sSL -o kaikki-hawaiian.jsonl https://kaikki.org/dictionary/Hawaiian/kaikki.org-dictionary-Hawaiian.jsonl
curl -sSL -o hawaiian-corpus.zip https://github.com/dohliam/hawaiian-corpus/archive/refs/heads/master.zip && unzip -q hawaiian-corpus.zip
curl -sSL -o cmudict.dict https://raw.githubusercontent.com/cmusphinx/cmudict/master/cmudict.dict
mkdir -p worcomal-old && curl -sSL -o worcomal-old/new-all.tsv https://raw.githubusercontent.com/wswu/worcomal-old/master/out/output/new-all.tsv
cd ../..
uv run reo build
```

`reo build` requires all three source inputs: Kaikki, corpus frequencies, and the
Worcomal compound table. It rejects missing inputs or a build with no usable entries
or recipes before replacing saved resources. If publishing an output fails, it restores
the previous outputs; a failed restoration reports the retained backup directory.
For `--db PATH`, recipes are stored and read as `recipes.json` beside that database.

## Usage

```
uv run reo exists ia                 # every modern spelling hidden behind one traditional form
uv run reo exists hoomaemae          # diacritic-insensitive lookup with base-form hints
uv run reo gloss pollution           # English concept search over existing entries
uv run reo generate satellite        # compounding recipes + loanword forms, ranked
uv run reo generate --seed ulia --pair "lāhui,hulu" --cognate mi:tangata --loan nylon
uv run reo eval                      # hit@k of committee words per guideline
```

The notebooks in `notebooks/` walk through the lexicon and each generator with the
committee's own examples. Select the project's Python 3.12 `.venv` as the kernel and
start from the project root or its `notebooks/` directory. Both notebooks open the
saved database read-only and report missing resources without creating an empty one.

## Layout

```
src/reo/
  ortho.py, phon.py        orthography and phonology
  lexicon/                 schema, ingesters, SQLite store
  search/                  exists lookup, gloss matching
  generate/                one module per guideline, plus rank.py
  eval.py                  hit@k against committee coinages
  cli.py                   reo build | exists | gloss | generate | eval
tests/                     pytest, one file per module
notebooks/                 walkthroughs
data/eval/                 committee example cases
docs/data-sources.md       rights log for every data source
```

## Data and rights

Only openly licensed data is stored or redistributed. Pukui-Elbert and Māmaka Kaiao are
copyrighted and are used only with permission through an export, never by scraping.
Details and dates are in `docs/data-sources.md`.

## References

- Kōmike Huaʻōlelo. Māmaka Kaiao: A Modern Hawaiian Vocabulary. UH Press, 2003.
- Kimura and Counceller. Indigenous New Words Creation: Perspectives from Alaska and
  Hawaiʻi. In Indigenous Language Revitalization, 2009.
- Walker, Wu, Torres Fischer, Kimura. Kuene: A Web Platform for Facilitating Hawaiian
  Word Neologism. ComputEL-8, 2025.
- Wu and Yarowsky. Massively Translingual Compound Analysis and Translation Discovery.
  LREC 2018.
- Kapali, Williamson, Wu. Statistical and Neural Methods for Hawaiian Orthography
  Modernization. EMNLP 2025.
- Parker Jones. Loanwords in Hawaiian.
