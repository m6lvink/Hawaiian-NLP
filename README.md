# Hawaiian-NLP

A lexicon and word-coining toolkit for ʻōlelo Hawaiʻi, built for the Hawaiian Lexicon
Committee (Kōmike Huaʻōlelo) as a SCIPE CI-REO research project at UH Hilo.

## What it does

- Normalizes spelling (ʻokina variants, kahakō) and converts modern spelling to traditional.
- Splits words into syllables and checks them against Hawaiian sound rules.
- Builds one searchable lexicon from open sources (the English Wiktionary Hawaiian extract
  and HawCorpus word counts). Pukui-Elbert and Māmaka Kaiao are not in it yet, so "not found"
  only means not in these sources.
- `exists` looks a word up exactly, without diacritics, one edit away, and by base form,
  with corpus counts. `gloss` searches by English meaning.
- `generate` suggests candidate words by committee guideline:
  - G4 affixes (paʻapū to hoʻopaʻapūhia)
  - G6 compounds, using the cross-lingual recipes from Wu and Yarowsky 2018
- Candidates are ranked by guideline, length, recipe support and whether the form already
  exists. 

## Setup

Python 3.12 and [uv](https://docs.astral.sh/uv/). One `uv sync` sets up the toolkit, `Research/` and
`matching-study/` (torch included).

```
uv sync
mkdir -p data/raw && cd data/raw
curl -sSL -o kaikki-hawaiian.jsonl https://kaikki.org/dictionary/Hawaiian/kaikki.org-dictionary-Hawaiian.jsonl
curl -sSL -o hawaiian-corpus.zip https://github.com/dohliam/hawaiian-corpus/archive/refs/heads/master.zip && unzip -q hawaiian-corpus.zip
mkdir -p worcomal-old && curl -sSL -o worcomal-old/new-all.tsv https://raw.githubusercontent.com/wswu/worcomal-old/master/out/output/new-all.tsv
cd ../..
uv run reo build
```

`reo build` writes `data/build/reo.db` and `data/build/recipes.json`.

## Usage

```
uv run reo exists ia                 # every modern spelling behind one traditional form
uv run reo exists hoomaemae          # lookup without diacritics, with base-form hints
uv run reo gloss pollution           # search existing entries by English meaning
uv run reo generate satellite        # compounds from recipes, ranked
uv run reo generate --seed paʻapū     # affixed forms of a Hawaiian word
```

## Layout

```
src/reo/
  ortho.py, phon.py        spelling and sounds
  lexicon/                 schema, loaders, SQLite store
  search/                  exists lookup, gloss matching
  generate/                one module per guideline, plus rank.py
  cli.py                   reo build | exists | gloss | generate
Research/                  October recipe vs neural comparison (see its README)
matching-study/            recipe matching study, overlap and oracle checks (see its README)
```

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

## Author
Built by [Melvin Kaneshiro](https://melvinkaneshiro.com).
