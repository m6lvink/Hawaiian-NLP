import pytest
from typer.testing import CliRunner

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
