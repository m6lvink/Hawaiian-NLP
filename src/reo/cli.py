from pathlib import Path
from shutil import copy2, rmtree
from tempfile import mkdtemp

import typer

from reo.eval import candidatesFor, hitRank, readCases, summarize
from reo.generate.affix import affix
from reo.generate.base import Candidate
from reo.generate.blend import blend
from reo.generate.blend import compound as juxtapose
from reo.generate.compound import buildRecipes, compoundsForConcept, loadRecipes
from reo.generate.extend import extend
from reo.generate.loan import fromPronunciation, fromSpelling, loadCmudict
from reo.generate.polynesian import CORRESPONDENCES, reflex
from reo.generate.rank import rank
from reo.generate.redup import reduplicate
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

# paths assume the source tree layout (uv run); not valid for an installed wheel
ROOT = Path(__file__).resolve().parents[2]
DEFAULT_DB = ROOT / "data" / "build" / "reo.db"
KAIKKI = ROOT / "data" / "raw" / "kaikki-hawaiian.jsonl"
FREQLIST = ROOT / "data" / "raw" / "hawaiian-corpus-master" / "data" / "freqlist_haw.txt"
WORCOMAL = ROOT / "data" / "raw" / "worcomal-old" / "new-all.tsv"
RECIPES = ROOT / "data" / "build" / "recipes.json"
CMUDICT = ROOT / "data" / "raw" / "cmudict.dict"
EVAL_CASES = ROOT / "data" / "eval" / "committee-examples.csv"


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
    if db.resolve() == recipePath.resolve():
        raise typer.BadParameter("database and recipe output paths must differ")
    db.parent.mkdir(parents=True, exist_ok=True)
    recipePath.parent.mkdir(parents=True, exist_ok=True)
    staging = Path(mkdtemp(prefix=".reo-build-", dir=db.parent))
    tmpDb, tmpRecipes = staging / "reo.db", staging / "recipes.json"
    keepStage = False
    try:
        conn = store.connect(tmpDb)
        try:
            entries = loadKaikki(kaikki)
            store.insertEntries(conn, entries)
            freq = loadFreqList(freqlist)
            store.insertFreq(conn, freq, HAWCORPUS)
        finally:
            conn.close()
        n = buildRecipes(WORCOMAL, tmpRecipes)
        if not entries or not n:
            raise typer.BadParameter("build requires Hawaiian entries and usable compound recipes")
        outputs = [(tmpDb, db), (tmpRecipes, recipePath)]
        backups = {}
        for position, (_, target) in enumerate(outputs):
            backup = staging / f"output-{position}.backup"
            if target.exists():
                copy2(target, backup)
                backups[target] = backup
            else:
                backups[target] = None
        published = []
        try:
            for source, target in outputs:
                source.replace(target)
                published.append(target)
        except OSError as error:
            try:
                for target in reversed(published):
                    if backups[target] is None:
                        target.unlink(missing_ok=True)
                    else:
                        backups[target].replace(target)
            except OSError as restoreError:
                keepStage = True
                raise typer.BadParameter(
                    f"restore failed; backups retained at {staging}: {restoreError}"
                ) from restoreError
            raise typer.BadParameter(f"could not publish resources: {error}") from error
    except OSError as error:
        raise typer.BadParameter(f"build failed: {error}") from error
    finally:
        if not keepStage:
            rmtree(staging, ignore_errors=True)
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
    seed: list[str] = typer.Option([], help="Hawaiian seed word for reduplication/affixation"),
    pair: list[str] = typer.Option([], help="two Hawaiian words 'a,b' to compound and blend"),
    cognate: list[str] = typer.Option([], help="lang:word, e.g. mi:tangata (mi ty sm to rar ppn)"),
    loan: list[str] = typer.Option([], help="English word to Hawaiianize"),
    db: Path = DEFAULT_DB,
    limit: int = typer.Option(30, min=1),
) -> None:
    if not (concept or seed or pair or cognate or loan):
        typer.echo("give a concept and/or --seed, --pair, --cognate, --loan; see --help")
        raise typer.Exit(code=2)
    seed = [normalize(value.strip(), lower=True) for value in seed]
    if any(not isValidHawaiian(value, strict=True) for value in seed):
        raise typer.BadParameter("--seed requires a nonempty Hawaiian word")
    conn = _open(db)
    recipePath = _recipesFor(db)
    if concept and not recipePath.exists():
        typer.echo("note: no compounding recipes built (worcomal data missing); G6 skipped")
    cands: list[Candidate] = []
    existing: list[Candidate] = []
    if concept:
        if recipePath.exists():
            recipes = loadRecipes(recipePath)
            cands += compoundsForConcept(concept, recipes, lambda g: headwordsForGloss(conn, g))
        existing = extend(conn, concept)
    for s in seed:
        cands += reduplicate(s) + affix(s)
    for p in pair:
        a, b = _split(p, ",", "--pair expects two words separated by a comma, e.g. lāhui,hulu")
        cands += blend(a, b) + juxtapose(a, b)
    for c in cognate:
        lang, word = _split(c, ":", "--cognate expects lang:word, e.g. mi:tangata")
        if lang not in CORRESPONDENCES:
            raise typer.BadParameter(f"unknown language {lang}; use {' '.join(CORRESPONDENCES)}")
        cands += reflex(word, lang)
    words = loan or ([concept] if concept and " " not in concept else [])
    cmu = loadCmudict(CMUDICT) if words and CMUDICT.exists() else {}
    for w in words:
        cands += fromSpelling(w) + fromPronunciation(w, cmu)
    if existing:
        typer.echo("[already in the lexicon]")
        for c in existing:
            typer.echo(f"      {c.form:<20} {c.rationale}")
        typer.echo("")
    ranked = rank(cands, conn)[:limit]
    for c in ranked:
        flag = "" if c.scores.get("novel", 1) else "  [exists]"
        typer.echo(f"{c.scores['total']:.2f}  G{c.guideline:<2} {c.form:<20} {c.rationale}{flag}")
    if not ranked:
        typer.echo("no candidates")


@app.command()
def eval(cases: Path = EVAL_CASES, db: Path = DEFAULT_DB) -> None:
    # hit@k of the committee's own words against the generators
    conn = _open(db)
    recipePath = _recipesFor(db)
    for asset in (recipePath, CMUDICT):
        if not asset.exists():
            raise typer.BadParameter(f"eval needs {asset}; see README setup")
    recipes = loadRecipes(recipePath)
    cmu = loadCmudict(CMUDICT)
    results = []
    for case in readCases(cases):
        ranked = candidatesFor(case, conn, recipes, cmu)
        r = hitRank(case["expected"], ranked)
        results.append((int(case["guideline"]), r))
        typer.echo(f"G{case['guideline']:<2} {case['expected']:<16} rank {r if r else '-'}")
    for g, stats in summarize(results).items():
        typer.echo(
            f"G{g}: n={stats['n']:.0f}  "
            + "  ".join(f"{k}={v:.2f}" for k, v in stats.items() if k != "n")
        )


def _split(value: str, sep: str, message: str) -> tuple[str, str]:
    parts = [x.strip() for x in value.split(sep)]
    if len(parts) != 2 or not all(parts):
        raise typer.BadParameter(message)
    return parts[0], parts[1]


def _section(title: str, entries: list[Entry]) -> None:
    if not entries:
        return
    typer.echo(f"\n[{title}]")
    for e in entries:
        cls = f" {e.posClass}" if e.posClass else ""
        typer.echo(f"  {e.headword}  ({e.pos}{cls}; {e.source})")
        for s in e.senses[:3]:
            typer.echo(f"      - {s.gloss}")
