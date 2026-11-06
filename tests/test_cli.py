import json
from pathlib import Path

import pytest
from typer.testing import CliRunner

from reo import cli
from reo.cli import app
from reo.lexicon import store
from reo.lexicon.schema import Entry, Sense
from reo.ortho import stripDiacritics

runner = CliRunner()


@pytest.fixture
def db(tmp_path):
    path = tmp_path / "t.db"
    conn = store.connect(path)
    store.insertEntries(
        conn,
        [
            Entry(
                headword="Hawaiʻi",
                headwordTs=stripDiacritics("hawaiʻi"),
                pos="name",
                source="t",
                senses=[Sense(gloss="Hawaii; o'clock-free gloss")],
            ),
            Entry(
                headword="hale",
                headwordTs="hale",
                pos="noun",
                source="t",
                senses=[Sense(gloss="house")],
            ),
        ],
    )
    conn.close()
    return path


def test_exists_matches_capitalized_headword(db):
    r = runner.invoke(app, ["exists", "hawaiʻi", "--db", str(db)])
    assert r.exit_code == 0 and "[exact]" in r.output and "Hawaiʻi" in r.output
    assert "same traditional spelling" not in r.output


@pytest.mark.parametrize("q", ["o'clock", "mother-in-law", 'house"', "NOT house", "(house", ""])
def test_gloss_survives_fts_syntax(db, q):
    r = runner.invoke(app, ["gloss", q, "--db", str(db)])
    assert r.exit_code == 0, r.output


def test_gloss_hit(db):
    r = runner.invoke(app, ["gloss", "house", "--db", str(db)])
    assert "hale" in r.output


@pytest.mark.parametrize(
    "args",
    [
        ["--cognate", "tangata"],
        ["--cognate", "xx:tangata"],
        ["--pair", "hale"],
        ["--pair", "hale,"],
    ],
)
def test_generate_rejects_malformed_options(db, args):
    r = runner.invoke(app, ["generate", *args, "--db", str(db)])
    assert r.exit_code == 2
    assert "Traceback" not in r.output


def test_generate_without_inputs_prints_usage(db):
    r = runner.invoke(app, ["generate", "--db", str(db)])
    assert r.exit_code == 2 and "--seed" in r.output


def test_generate_runs(db):
    r = runner.invoke(
        app, ["generate", "--cognate", "mi:tangata", "--loan", "nylon", "--db", str(db)]
    )
    assert r.exit_code == 0 and "kanaka" in r.output and "nilona" in r.output


def test_missing_db_is_a_clean_error(tmp_path):
    missing = tmp_path / "nope" / "x.db"
    r = runner.invoke(app, ["exists", "hale", "--db", str(missing)])
    assert r.exit_code == 2 and "reo build" in r.output
    assert not missing.exists()


@pytest.mark.parametrize("seed", ["", "   ", "xyz"])
def test_generate_rejects_invalid_seed(db, seed):
    result = runner.invoke(app, ["generate", "--seed", seed, "--db", str(db)])
    assert result.exit_code == 2
    assert "--seed" in result.output
    assert "Traceback" not in result.output


@pytest.fixture
def buildFiles(tmp_path, monkeypatch):
    output = tmp_path / "custom"
    output.mkdir()
    dbPath = output / "reo.db"
    recipePath = output / "recipes.json"
    dbPath.write_bytes(b"previous database")
    recipePath.write_text('{"previous": true}', encoding="utf-8")
    globalRecipes = tmp_path / "global-recipes.json"
    globalRecipes.write_text('{"global": true}', encoding="utf-8")
    kaikki = tmp_path / "kaikki.jsonl"
    records = [
        {"word": word, "lang_code": "haw", "pos": "noun", "senses": [{"glosses": [gloss]}]}
        for word, gloss in [("hale", "house"), ("maʻi", "sick"), ("halemaʻi", "hospital")]
    ]
    kaikki.write_text("\n".join(json.dumps(row, ensure_ascii=False) for row in records), encoding="utf-8")
    freqlist = tmp_path / "freqlist.txt"
    freqlist.write_text("5\thale\n3\tmaʻi\n", encoding="utf-8")
    compounds = tmp_path / "compounds.tsv"
    compounds.write_text(
        "hospital\tde\tkrankenhaus\tkranken\tsick\thaus\thouse\tconcat\n"
        "hospital\tnl\tziekenhuis\tzieken\tsick\thuis\thouse\tconcat\n",
        encoding="utf-8",
    )
    cmu = tmp_path / "cmudict.dict"
    cmu.write_text("", encoding="utf-8")
    monkeypatch.setattr(cli, "WORCOMAL", compounds)
    monkeypatch.setattr(cli, "RECIPES", globalRecipes)
    monkeypatch.setattr(cli, "CMUDICT", cmu)
    return {
        "db": dbPath,
        "recipes": recipePath,
        "global": globalRecipes,
        "kaikki": kaikki,
        "freqlist": freqlist,
        "compounds": compounds,
        "args": ["build", "--db", str(dbPath), "--kaikki", str(kaikki), "--freqlist", str(freqlist)],
    }


@pytest.mark.parametrize("sourceState", ["missing", "empty", "malformed"])
def test_build_rejects_unusable_compounds_without_replacing_outputs(buildFiles, sourceState):
    if sourceState == "missing":
        buildFiles["compounds"].unlink()
    else:
        buildFiles["compounds"].write_text("" if sourceState == "empty" else "not a compound row\n", encoding="utf-8")
    before = {name: buildFiles[name].read_bytes() for name in ("db", "recipes", "global")}
    result = runner.invoke(app, buildFiles["args"])
    assert result.exit_code != 0
    assert "Traceback" not in result.output
    assert {name: buildFiles[name].read_bytes() for name in before} == before
    assert set(buildFiles["db"].parent.iterdir()) == {buildFiles["db"], buildFiles["recipes"]}


def test_custom_build_generate_and_eval_use_the_same_resource_bundle(buildFiles, tmp_path):
    globalBefore = buildFiles["global"].read_bytes()
    result = runner.invoke(app, buildFiles["args"])
    assert result.exit_code == 0, result.output
    recipes = json.loads(buildFiles["recipes"].read_text(encoding="utf-8"))
    assert recipes["hospital"]["pairs"] == [["sick", "house", 2]]
    assert buildFiles["global"].read_bytes() == globalBefore
    conn = store.connect(buildFiles["db"], mustExist=True)
    try:
        assert conn.execute("SELECT COUNT(*) FROM entries").fetchone()[0] == 3
    finally:
        conn.close()
    generated = runner.invoke(app, ["generate", "hospital", "--db", str(buildFiles["db"])])
    assert generated.exit_code == 0, generated.output
    assert "G6" in generated.output and "halemaʻi" in generated.output
    cases = tmp_path / "cases.csv"
    cases.write_text("concept,guideline,expected,inputs\nhospital,6,halemaʻi,\n", encoding="utf-8")
    evaluated = runner.invoke(app, ["eval", "--db", str(buildFiles["db"]), "--cases", str(cases)])
    assert evaluated.exit_code == 0, evaluated.output
    assert "halemaʻi" in evaluated.output and "rank 2" in evaluated.output
    assert buildFiles["global"].read_bytes() == globalBefore


@pytest.mark.parametrize("existingOutputs", [True, False])
def test_build_restores_outputs_if_recipe_publication_fails(buildFiles, monkeypatch, existingOutputs):
    if not existingOutputs:
        buildFiles["db"].unlink()
        buildFiles["recipes"].unlink()
    paths = [buildFiles[name] for name in ("db", "recipes", "global")]
    before = {path: path.read_bytes() if path.exists() else None for path in paths}
    realReplace = Path.replace

    def failRecipeReplace(path, target):
        if Path(target) in {buildFiles["recipes"], buildFiles["global"]} and "backup" not in path.name:
            raise PermissionError("simulated recipe publication failure")
        return realReplace(path, target)

    monkeypatch.setattr(Path, "replace", failRecipeReplace)
    result = runner.invoke(app, buildFiles["args"])
    assert result.exit_code != 0
    assert {path: path.read_bytes() if path.exists() else None for path in paths} == before
    assert set(buildFiles["db"].parent.iterdir()) == ({buildFiles["db"], buildFiles["recipes"]} if existingOutputs else set())
