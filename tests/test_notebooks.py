import json
import sqlite3
import sys
from pathlib import Path

import pytest

from reo.lexicon import store
from reo.lexicon.schema import Entry, Sense

NOTEBOOKS = ["01_lexicon_and_exists.ipynb", "02_candidate_generation.ipynb"]


def setupCode(name):
    notebook = json.loads((Path(__file__).resolve().parents[1] / "notebooks" / name).read_text(encoding="utf-8"))
    source = next(cell["source"] for cell in notebook["cells"] if cell["cell_type"] == "code")
    return "".join(source) if isinstance(source, list) else source


@pytest.fixture
def notebookProject(tmp_path):
    projectRoot = tmp_path / "project"
    (projectRoot / "src/reo").mkdir(parents=True)
    (projectRoot / "notebooks").mkdir()
    (projectRoot / "data/raw").mkdir(parents=True)
    dbPath = projectRoot / "data/build/reo.db"
    conn = store.connect(dbPath)
    store.insertEntries(conn, [Entry(headword="hale", headwordTs="hale", pos="noun", source="fixture", senses=[Sense(gloss="house")])])
    conn.close()
    (projectRoot / "data/build/recipes.json").write_text(json.dumps({"hospital": {"langs": 2, "pairs": [["sick", "house", 2]]}}), encoding="utf-8")
    (projectRoot / "data/raw/cmudict.dict").write_text("NYLON N AY1 L AA0 N\n", encoding="utf-8")
    return projectRoot


@pytest.mark.parametrize("name", NOTEBOOKS)
@pytest.mark.parametrize("launchFolder", [".", "notebooks"])
def test_notebookSetupUsesSameReadOnlyDatabaseFromEitherDirectory(notebookProject, monkeypatch, name, launchFolder):
    dbPath = notebookProject / "data/build/reo.db"
    before = dbPath.read_bytes()
    monkeypatch.chdir(notebookProject / launchFolder)
    monkeypatch.setattr(sys, "path", list(sys.path))
    namespace = {}
    try:
        exec(compile(setupCode(name), name, "exec"), namespace)
        conn = namespace["conn"]
        assert Path(conn.execute("PRAGMA database_list").fetchone()[2]).resolve() == dbPath.resolve()
        assert conn.execute("select count(*) from entries").fetchone()[0] == 1
        with pytest.raises(sqlite3.OperationalError, match="readonly"):
            conn.execute("DELETE FROM entries")
    finally:
        if "conn" in namespace:
            namespace["conn"].close()
    assert dbPath.read_bytes() == before
    assert not (notebookProject.parent / "data").exists()


@pytest.mark.parametrize("name", NOTEBOOKS)
def test_notebookMissingDatabaseFailsWithoutCreatingOne(notebookProject, monkeypatch, name):
    dbPath = notebookProject / "data/build/reo.db"
    dbPath.unlink()
    monkeypatch.chdir(notebookProject)
    monkeypatch.setattr(sys, "path", list(sys.path))
    namespace = {}
    try:
        with pytest.raises(FileNotFoundError, match="lexicon"):
            exec(compile(setupCode(name), name, "exec"), namespace)
    finally:
        if "conn" in namespace:
            namespace["conn"].close()
    assert not dbPath.exists()
    assert not (notebookProject.parent / "data").exists()


@pytest.mark.parametrize("name", NOTEBOOKS)
def test_notebookOutsideProjectFailsWithoutCreatingFiles(tmp_path, monkeypatch, name):
    launch = tmp_path / "unrelated"
    launch.mkdir()
    monkeypatch.chdir(launch)
    monkeypatch.setattr(sys, "path", list(sys.path))
    namespace = {}
    try:
        with pytest.raises(FileNotFoundError, match="project"):
            exec(compile(setupCode(name), name, "exec"), namespace)
    finally:
        if "conn" in namespace:
            namespace["conn"].close()
    assert list(tmp_path.iterdir()) == [launch]
