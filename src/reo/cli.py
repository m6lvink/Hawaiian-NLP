from pathlib import Path

import typer

from reo.generate.affix import affix
from reo.generate.base import Candidate
from reo.generate.compound import buildRecipes, compoundsForConcept, loadRecipes
from reo.generate.rank import rank
from reo.lexicon import store
from reo.lexicon.ingest_hawcorpus import SOURCE as HAWCORPUS
from reo.lexicon.ingest_hawcorpus import loadFreqList
from reo.lexicon.ingest_kaikki import loadKaikki
from reo.lexicon.schema import Entry
from reo.ortho import normalize
from reo.phon import isValidHawaiian
from reo.search.exists import lookup
from reo.search.glosses import headwordsForGloss

app = typer.Typer(no_args_is_help=True, add_completion=False)

# paths are relative to the repo, so run with uv from the project folder
ROOT = Path(__file__).resolve().parents[2]
DEFAULT_DB = ROOT / "data" / "build" / "reo.db"
KAIKKI = ROOT / "data" / "raw" / "kaikki-hawaiian.jsonl"
FREQLIST = ROOT / "data" / "raw" / "hawaiian-corpus-master" / "data" / "freqlist_haw.txt"
WORCOMAL = ROOT / "data" / "raw" / "worcomal-old" / "new-all.tsv"
RECIPES = ROOT / "data" / "build" / "recipes.json"


def _open(db: Path):
    try:
        return store.connect(db, mustExist=True)
    except FileNotFoundError as err:
        raise typer.BadParameter(str(err)) from err


def _recipesFor(db: Path) -> Path:
    return RECIPES if db.resolve() == DEFAULT_DB.resolve() else db.parent / "recipes.json"


@app.command()
def build(db: Path = DEFAULT_DB, kaikki: Path = KAIKKI, freqlist: Path = FREQLIST) -> None:
    for path in (kaikki, freqlist, WORCOMAL):
        if not path.is_file():
            raise typer.BadParameter(f"missing input {path}; see README setup")
    recipePath = _recipesFor(db)
    db.parent.mkdir(parents=True, exist_ok=True)
    db.unlink(missing_ok=True)  # always rebuild from scratch
    conn = store.connect(db)
    entries = loadKaikki(kaikki)
    store.insertEntries(conn, entries)
    freq = loadFreqList(freqlist)
    store.insertFreq(conn, freq, HAWCORPUS)
    conn.close()
    n = buildRecipes(WORCOMAL, recipePath)
    typer.echo(f"{len(entries)} entries, {len(freq)} frequency rows -> {db}")
    typer.echo(f"{n} compounding recipes -> {recipePath}")


@app.command()
def exists(word: str, db: Path = DEFAULT_DB) -> None:
    conn = _open(db)
    report = lookup(conn, word)
    typer.echo(f"query: {report.query}  (traditional: {report.queryTs})")
    typer.echo(
        f"corpus count: {report.corpusExact} exact spelling,"
        f" {report.corpusCount} across all spellings of '{report.queryTs}'"
    )
    _section("exact", report.exact)
    _section("same traditional spelling", report.sameSpellingTs)
    _section("near miss (1 edit)", report.nearMiss)
    for stem, hits in report.stems.items():
        _section(f"possible base: {stem}", hits)
    if not report.found:
        typer.echo("no exact entry found")


@app.command()
def gloss(query: str, db: Path = DEFAULT_DB, limit: int = typer.Option(20, min=1)) -> None:
    conn = _open(db)
    hits = store.searchGloss(conn, query, limit)
    _section(f"gloss search: {query}", hits)
    if not hits:
        typer.echo("no entries match")


@app.command()
def generate(
    concept: str = typer.Argument("", help="English concept, e.g. 'satellite'"),
    seed: list[str] = typer.Option([], help="Hawaiian seed word for affixation"),
    db: Path = DEFAULT_DB,
    limit: int = typer.Option(30, min=1),
) -> None:
    if not (concept or seed):
        typer.echo("give a concept and/or --seed; see --help")
        raise typer.Exit(code=2)
    seed = [normalize(value.strip(), lower=True) for value in seed]
    if any(not isValidHawaiian(value, strict=True) for value in seed):
        raise typer.BadParameter("--seed requires a nonempty Hawaiian word")
    conn = _open(db)
    recipePath = _recipesFor(db)
    if concept and not recipePath.exists():
        typer.echo("note: no compounding recipes built (worcomal data missing); G6 skipped")
    cands: list[Candidate] = []
    if concept:
        if recipePath.exists():
            recipes = loadRecipes(recipePath)
            cands += compoundsForConcept(concept, recipes, lambda g: headwordsForGloss(conn, g))
    for s in seed:
        cands += affix(s)
    ranked = rank(cands, conn)[:limit]
    for c in ranked:
        flag = "" if c.scores.get("novel", 1) else "  [exists]"
        typer.echo(f"{c.scores['total']:.2f}  G{c.guideline:<2} {c.form:<20} {c.rationale}{flag}")
    if not ranked:
        typer.echo("no candidates")


def _section(title: str, entries: list[Entry]) -> None:
    if not entries:
        return
    typer.echo(f"\n[{title}]")
    for e in entries:
        cls = f" {e.posClass}" if e.posClass else ""
        typer.echo(f"  {e.headword}  ({e.pos}{cls}; {e.source})")
        for s in e.senses[:3]:
            typer.echo(f"      - {s.gloss}")
