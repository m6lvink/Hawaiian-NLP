import json
import re
import sqlite3
from pathlib import Path

from reo.lexicon.schema import Entry, Sense

SCHEMA = """
CREATE TABLE IF NOT EXISTS entries (
    id INTEGER PRIMARY KEY,
    headword TEXT NOT NULL,
    headwordKey TEXT NOT NULL,
    headwordTs TEXT NOT NULL,
    syllables TEXT NOT NULL,
    pos TEXT NOT NULL,
    posClass TEXT,
    source TEXT NOT NULL,
    year INTEGER,
    etymology TEXT,
    derivation TEXT,
    tags TEXT NOT NULL,
    stratum TEXT NOT NULL DEFAULT 'native',
    sourceId TEXT
);
CREATE INDEX IF NOT EXISTS idx_entries_headwordKey ON entries(headwordKey);
CREATE INDEX IF NOT EXISTS idx_entries_headwordTs ON entries(headwordTs);
CREATE TABLE IF NOT EXISTS senses (
    id INTEGER PRIMARY KEY,
    entryId INTEGER NOT NULL REFERENCES entries(id),
    gloss TEXT NOT NULL,
    tags TEXT NOT NULL,
    examples TEXT NOT NULL
);
CREATE VIRTUAL TABLE IF NOT EXISTS glossFts USING fts5(gloss, entryId UNINDEXED);
CREATE TABLE IF NOT EXISTS freq (
    word TEXT NOT NULL,
    wordTs TEXT NOT NULL,
    count INTEGER NOT NULL,
    source TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_freq_wordTs ON freq(wordTs);
"""


_fts_token = re.compile(r"[^\w\sʻāēīōūĀĒĪŌŪ]", re.UNICODE)


def fts_query(text: str) -> str:
    """Turn user text into an FTS5 query (each word quoted, punctuation dropped)."""
    tokens = _fts_token.sub(" ", text).split()
    return " ".join('"' + t.replace('"', '""') + '"' for t in tokens)


def connect(db_path: Path | str, must_exist: bool = False) -> sqlite3.Connection:
    """Open the lexicon database.

    With must_exist it opens read-only and fails if the lexicon is missing or empty;
    otherwise the tables are created if needed.
    """
    path = Path(db_path)
    if must_exist:
        if not path.exists() or not _has_entries(path):
            raise FileNotFoundError(
                f"lexicon database not found or empty: {path} (run `reo build` first)"
            )
        conn = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
        conn.row_factory = sqlite3.Row
        return conn
    if str(db_path) != ":memory:":
        path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    conn.executescript(SCHEMA)
    return conn


def insert_entries(conn: sqlite3.Connection, entries: list[Entry]) -> None:
    """Save entries and their senses, and index the glosses for search."""
    for e in entries:
        cur = conn.execute(
            "INSERT INTO entries (headword, headwordKey, headwordTs, syllables, pos, posClass,"
            " source, year, etymology, derivation, tags, stratum, sourceId)"
            " VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (
                e.headword,
                e.headword.lower(),
                e.headword_ts,
                json.dumps(e.syllables, ensure_ascii=False),
                e.pos,
                e.pos_class,
                e.source,
                e.year,
                e.etymology,
                e.derivation,
                json.dumps(e.tags, ensure_ascii=False),
                e.stratum,
                e.source_id,
            ),
        )
        entry_id = cur.lastrowid
        for s in e.senses:
            conn.execute(
                "INSERT INTO senses (entryId, gloss, tags, examples) VALUES (?,?,?,?)",
                (
                    entry_id,
                    s.gloss,
                    json.dumps(s.tags, ensure_ascii=False),
                    json.dumps(s.examples, ensure_ascii=False),
                ),
            )
            conn.execute("INSERT INTO glossFts (gloss, entryId) VALUES (?,?)", (s.gloss, entry_id))
    conn.commit()


def insert_freq(conn: sqlite3.Connection, rows: list[tuple[str, str, int]], source: str) -> None:
    """Save corpus frequency rows from one source."""
    conn.executemany(
        "INSERT INTO freq (word, wordTs, count, source) VALUES (?,?,?,?)",
        [(w, ts, c, source) for w, ts, c in rows],
    )
    conn.commit()


def _has_entries(path: Path) -> bool:
    try:
        probe = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
        row = probe.execute(
            "SELECT count(*) FROM sqlite_master WHERE type='table' AND name='entries'"
        ).fetchone()
        ok = bool(row[0]) and probe.execute("SELECT count(*) FROM entries").fetchone()[0] > 0
        probe.close()
        return ok
    except sqlite3.DatabaseError:
        return False


def _row_to_entry(conn: sqlite3.Connection, row: sqlite3.Row) -> Entry:
    senses = [
        Sense(gloss=s["gloss"], tags=json.loads(s["tags"]), examples=json.loads(s["examples"]))
        for s in conn.execute("SELECT * FROM senses WHERE entryId = ?", (row["id"],))
    ]
    return Entry(
        headword=row["headword"],
        headword_ts=row["headwordTs"],
        syllables=json.loads(row["syllables"]),
        pos=row["pos"],
        pos_class=row["posClass"],
        senses=senses,
        source=row["source"],
        year=row["year"],
        etymology=row["etymology"],
        derivation=row["derivation"],
        tags=json.loads(row["tags"]),
        stratum=row["stratum"],
        source_id=row["sourceId"],
    )


def find_by_headword(conn: sqlite3.Connection, headword: str) -> list[Entry]:
    """Entries whose headword matches exactly, ignoring case."""
    # case-insensitive so proper nouns (i'oa) match a lowercased query
    rows = conn.execute(
        "SELECT * FROM entries WHERE headwordKey = ?", (headword.lower(),)
    ).fetchall()
    return [_row_to_entry(conn, r) for r in rows]


def find_by_ts(conn: sqlite3.Connection, headword_ts: str) -> list[Entry]:
    """Entries that share a traditional spelling (no ʻokina or kahakō)."""
    rows = conn.execute("SELECT * FROM entries WHERE headwordTs = ?", (headword_ts,)).fetchall()
    return [_row_to_entry(conn, r) for r in rows]


def all_headwords_ts(conn: sqlite3.Connection) -> list[str]:
    return [r[0] for r in conn.execute("SELECT DISTINCT headwordTs FROM entries")]


def search_gloss(conn: sqlite3.Connection, query: str, limit: int = 20) -> list[Entry]:
    """Entries whose English glosses match the query, best match first."""
    match = fts_query(query)
    if not match:
        return []
    # Limit counts distinct entries (ranked by their best-matching sense)
    rows = conn.execute(
        "SELECT e.* FROM (SELECT entryId, min(rank) AS best FROM glossFts"
        " WHERE glossFts MATCH ? GROUP BY entryId ORDER BY best LIMIT ?) g"
        " JOIN entries e ON e.id = g.entryId ORDER BY g.best",
        (match, limit),
    ).fetchall()
    return [_row_to_entry(conn, r) for r in rows]


def frequency(conn: sqlite3.Connection, word_ts: str) -> int:
    """Corpus count summed over every modern spelling of this traditional spelling."""
    row = conn.execute("SELECT SUM(count) FROM freq WHERE wordTs = ?", (word_ts,)).fetchone()
    return int(row[0] or 0)


def frequency_exact(conn: sqlite3.Connection, word: str) -> int:
    """Corpus count for this exact spelling."""
    row = conn.execute("SELECT SUM(count) FROM freq WHERE word = ?", (word,)).fetchone()
    return int(row[0] or 0)
