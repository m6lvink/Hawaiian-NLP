import json
import sqlite3
from pathlib import Path

from reo.lexicon.schema import Entry, Sense

SCHEMA = """
CREATE TABLE IF NOT EXISTS entries (
    id INTEGER PRIMARY KEY,
    headword TEXT NOT NULL,
    headwordTs TEXT NOT NULL,
    syllables TEXT NOT NULL,
    pos TEXT NOT NULL,
    posClass TEXT,
    source TEXT NOT NULL,
    year INTEGER,
    etymology TEXT,
    derivation TEXT,
    tags TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_entries_headword ON entries(headword);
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


def connect(dbPath: Path | str) -> sqlite3.Connection:
    conn = sqlite3.connect(dbPath)
    conn.row_factory = sqlite3.Row
    conn.executescript(SCHEMA)
    return conn


def insertEntries(conn: sqlite3.Connection, entries: list[Entry]) -> None:
    for e in entries:
        cur = conn.execute(
            "INSERT INTO entries (headword, headwordTs, syllables, pos, posClass, source, year,"
            " etymology, derivation, tags) VALUES (?,?,?,?,?,?,?,?,?,?)",
            (
                e.headword,
                e.headwordTs,
                json.dumps(e.syllables, ensure_ascii=False),
                e.pos,
                e.posClass,
                e.source,
                e.year,
                e.etymology,
                e.derivation,
                json.dumps(e.tags, ensure_ascii=False),
            ),
        )
        entryId = cur.lastrowid
        for s in e.senses:
            conn.execute(
                "INSERT INTO senses (entryId, gloss, tags, examples) VALUES (?,?,?,?)",
                (
                    entryId,
                    s.gloss,
                    json.dumps(s.tags, ensure_ascii=False),
                    json.dumps(s.examples, ensure_ascii=False),
                ),
            )
            conn.execute("INSERT INTO glossFts (gloss, entryId) VALUES (?,?)", (s.gloss, entryId))
    conn.commit()


def insertFreq(conn: sqlite3.Connection, rows: list[tuple[str, str, int]], source: str) -> None:
    conn.executemany(
        "INSERT INTO freq (word, wordTs, count, source) VALUES (?,?,?,?)",
        [(w, ts, c, source) for w, ts, c in rows],
    )
    conn.commit()


def _rowToEntry(conn: sqlite3.Connection, row: sqlite3.Row) -> Entry:
    senses = [
        Sense(gloss=s["gloss"], tags=json.loads(s["tags"]), examples=json.loads(s["examples"]))
        for s in conn.execute("SELECT * FROM senses WHERE entryId = ?", (row["id"],))
    ]
    return Entry(
        headword=row["headword"],
        headwordTs=row["headwordTs"],
        syllables=json.loads(row["syllables"]),
        pos=row["pos"],
        posClass=row["posClass"],
        senses=senses,
        source=row["source"],
        year=row["year"],
        etymology=row["etymology"],
        derivation=row["derivation"],
        tags=json.loads(row["tags"]),
    )


def findByHeadword(conn: sqlite3.Connection, headword: str) -> list[Entry]:
    rows = conn.execute("SELECT * FROM entries WHERE headword = ?", (headword,)).fetchall()
    return [_rowToEntry(conn, r) for r in rows]


def findByTs(conn: sqlite3.Connection, headwordTs: str) -> list[Entry]:
    rows = conn.execute("SELECT * FROM entries WHERE headwordTs = ?", (headwordTs,)).fetchall()
    return [_rowToEntry(conn, r) for r in rows]


def allHeadwordsTs(conn: sqlite3.Connection) -> list[str]:
    return [r[0] for r in conn.execute("SELECT DISTINCT headwordTs FROM entries")]


def searchGloss(conn: sqlite3.Connection, query: str, limit: int = 20) -> list[Entry]:
    rows = conn.execute(
        "SELECT e.* FROM glossFts g JOIN entries e ON e.id = g.entryId"
        " WHERE glossFts MATCH ? ORDER BY rank LIMIT ?",
        (query, limit),
    ).fetchall()
    seen: set[int] = set()
    out: list[Entry] = []
    for r in rows:
        if r["id"] not in seen:
            seen.add(r["id"])
            out.append(_rowToEntry(conn, r))
    return out


def frequency(conn: sqlite3.Connection, wordTs: str) -> int:
    row = conn.execute("SELECT SUM(count) FROM freq WHERE wordTs = ?", (wordTs,)).fetchone()
    return int(row[0] or 0)
