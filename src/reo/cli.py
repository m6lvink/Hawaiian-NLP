from pathlib import Path

import typer

from reo.generate.affix import affix
from reo.generate.base import Candidate
from reo.generate.blend import blend
from reo.generate.compound import buildRecipes, compoundsForConcept, loadRecipes
from reo.generate.loan import fromPronunciation, fromSpelling, loadCmudict
from reo.generate.polynesian import reflex
from reo.generate.rank import rank
from reo.generate.redup import reduplicate
from reo.lexicon import store
from reo.lexicon.ingest_hawcorpus import SOURCE as HAWCORPUS
from reo.lexicon.ingest_hawcorpus import loadFreqList
from reo.lexicon.ingest_kaikki import loadKaikki
from reo.lexicon.schema import Entry
from reo.search.exists import lookup
from reo.search.glosses import headwordsForGloss

app = typer.Typer(no_args_is_help=True, add_completion=False)

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_DB = ROOT / "data" / "build" / "reo.db"
KAIKKI = ROOT / "data" / "raw" / "kaikki-hawaiian.jsonl"
FREQLIST = ROOT / "data" / "raw" / "hawaiian-corpus-master" / "data" / "freqlist_haw.txt"
WORCOMAL = ROOT / "data" / "raw" / "worcomal-old" / "new-all.tsv"
RECIPES = ROOT / "data" / "build" / "recipes.json"
CMUDICT = ROOT / "data" / "raw" / "cmudict.dict"


@app.command()
def build(db: Path = DEFAULT_DB, kaikki: Path = KAIKKI, freqlist: Path = FREQLIST) -> None:
    db.parent.mkdir(parents=True, exist_ok=True)
    if db.exists():
        db.unlink()
    conn = store.connect(db)
    entries = loadKaikki(kaikki)
    store.insertEntries(conn, entries)
    freq = loadFreqList(freqlist)
    store.insertFreq(conn, freq, HAWCORPUS)
    typer.echo(f"{len(entries)} entries, {len(freq)} frequency rows -> {db}")
    if WORCOMAL.exists():
        n = buildRecipes(WORCOMAL, RECIPES)
        typer.echo(f"{n} compounding recipes -> {RECIPES}")


@app.command()
def exists(word: str, db: Path = DEFAULT_DB) -> None:
    conn = store.connect(db)
    report = lookup(conn, word)
    typer.echo(f"query: {report.query}  (traditional: {report.queryTs})")
    typer.echo(f"corpus count: {report.corpusCount}")
    _section("exact", report.exact)
    _section("same traditional spelling", report.sameSpellingTs)
    _section("near miss (1 edit)", report.nearMiss)
    for stem, hits in report.stems.items():
        _section(f"possible base: {stem}", hits)
    if not report.found:
        typer.echo("no exact entry found")


@app.command()
def gloss(query: str, db: Path = DEFAULT_DB, limit: int = 20) -> None:
    conn = store.connect(db)
    _section(f"gloss search: {query}", store.searchGloss(conn, query, limit))


def _section(title: str, entries: list[Entry]) -> None:
    if not entries:
        return
    typer.echo(f"\n[{title}]")
    for e in entries:
        cls = f" {e.posClass}" if e.posClass else ""
        typer.echo(f"  {e.headword}  ({e.pos}{cls}; {e.source})")
        for s in e.senses[:3]:
            typer.echo(f"      - {s.gloss}")


@app.command()
def generate(
    concept: str = typer.Argument("", help="English concept, e.g. 'satellite'"),
    seed: list[str] = typer.Option([], help="Hawaiian seed word for reduplication/affixation"),
    pair: list[str] = typer.Option([], help="two Hawaiian words 'a,b' to compound and blend"),
    cognate: list[str] = typer.Option([], help="lang:word, e.g. mi:tangata (mi ty sm to rar ppn)"),
    loan: list[str] = typer.Option([], help="English word to Hawaiianize"),
    db: Path = DEFAULT_DB,
    limit: int = 30,
) -> None:
    conn = store.connect(db)
    cands: list[Candidate] = []
    if concept and RECIPES.exists():
        recipes = loadRecipes(RECIPES)
        cands += compoundsForConcept(concept, recipes, lambda g: headwordsForGloss(conn, g))
        for e in store.searchGloss(conn, f'"{concept}"', limit=5):
            cands.append(
                Candidate(e.headword, 8, [e.headword], f"existing entry: {e.senses[0].gloss}")
            )
    for s in seed:
        cands += reduplicate(s) + affix(s)
    for p in pair:
        a, b = [x.strip() for x in p.split(",", 1)]
        cands += blend(a, b)
        from reo.generate.blend import compound as juxtapose

        cands += juxtapose(a, b)
    for c in cognate:
        lang, word = c.split(":", 1)
        cands += reflex(word, lang)
    words = loan or ([concept] if concept and " " not in concept else [])
    cmu = loadCmudict(CMUDICT) if words and CMUDICT.exists() else {}
    for w in words:
        cands += fromSpelling(w) + fromPronunciation(w, cmu)
    ranked = rank(cands, conn)[:limit]
    for c in ranked:
        flag = "" if c.scores.get("novel", 1) else "  [exists]"
        typer.echo(f"{c.scores['total']:.2f}  G{c.guideline:<2} {c.form:<20} {c.rationale}{flag}")
    if not ranked:
        typer.echo("no candidates")
