import sqlite3
from dataclasses import dataclass, field

from reo.generate.affix import uncausative
from reo.lexicon import store
from reo.lexicon.schema import Entry
from reo.ortho import normalize, strip_diacritics
from reo.phon import mora_count, syllabify

PREFIXES = ["kālai"]
SUFFIXES = ["ʻia", "hia", "ana", "na"]
MIN_STEM_MORAS = 2


@dataclass
class ExistsReport:
    """Everything lookup() found for one query word."""

    query: str
    query_ts: str
    exact: list[Entry] = field(default_factory=list)
    same_spelling_ts: list[Entry] = field(default_factory=list)
    near_miss: list[Entry] = field(default_factory=list)
    stems: dict[str, list[Entry]] = field(default_factory=dict)
    corpus_count: int = 0  # All the spellings sharing the traditional form
    corpus_exact: int = 0  # Exact modern spelling

    @property
    def found(self) -> bool:
        return bool(self.exact or self.same_spelling_ts)


def lookup(conn: sqlite3.Connection, word: str, near_miss: bool = True) -> ExistsReport:
    """Look a word up in the lexicon.

    Checks the exact spelling, the traditional spelling, possible base words and, if
    near_miss is on, words one edit away. Also adds corpus counts.
    """
    query = normalize(word, lower=True)
    query_ts = strip_diacritics(query)
    report = ExistsReport(query=query, query_ts=query_ts)
    report.exact = store.find_by_headword(conn, query)
    report.same_spelling_ts = [
        e for e in store.find_by_ts(conn, query_ts) if e.headword.lower() != query
    ]
    if near_miss:
        report.near_miss = _near_misses(conn, query_ts)
    seen_ts: set[str] = set()
    for stem in candidate_stems(query):
        stem_ts = strip_diacritics(stem)
        if stem_ts in seen_ts:
            continue  # lookup is diacritic-insensitive (ala, 'ala) --> one section per spelling
        seen_ts.add(stem_ts)
        hits = store.find_by_ts(conn, stem_ts)
        if hits:
            report.stems[stem] = hits
    report.corpus_count = store.frequency(conn, query_ts)
    report.corpus_exact = store.frequency_exact(conn, query)
    return report


def candidate_stems(word: str) -> list[str]:
    """Possible base words, after stripping productive affixes and undoing reduplication."""
    stems: list[str] = uncausative(word)
    for p in PREFIXES:
        if word.startswith(p) and len(word) > len(p) + 1:
            stems.append(word[len(p) :])
    for s in SUFFIXES:
        if word.endswith(s) and len(word) > len(s) + 1:
            stems.append(word[: -len(s)])
    stems.extend(reduplication_stems(word))
    return [s for s in dict.fromkeys(stems) if _usable_stem(s)]


def _usable_stem(stem: str) -> bool:
    try:
        return mora_count(stem) >= MIN_STEM_MORAS
    except ValueError:
        return False


MIN_NEAR_MISS_LEN = 4
MAX_NEAR_MISS = 15


def _near_misses(conn: sqlite3.Connection, query_ts: str, max_distance: int = 1) -> list[Entry]:
    # short words have too many neighbours to be useful --> skip
    hits: list[Entry] = []
    if len(query_ts) < MIN_NEAR_MISS_LEN:
        return hits
    for ts in store.all_headwords_ts(conn):
        if ts != query_ts and abs(len(ts) - len(query_ts)) <= max_distance:
            if edit_distance(ts, query_ts) <= max_distance:
                hits.extend(store.find_by_ts(conn, ts))
    return hits[:MAX_NEAR_MISS]


def edit_distance(a: str, b: str) -> int:
    """Levenshtein distance between two strings."""
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        cur = [i]
        for j, cb in enumerate(b, 1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (ca != cb)))
        prev = cur
    return prev[-1]


def reduplication_stems(word: str) -> list[str]:
    """Base words left after undoing full or partial reduplication."""
    # full (ma'e -> ma'ema'e) and partial (ulia -> ulialia) reduplication collapse
    try:
        syl = syllabify(word)
    except ValueError:
        return []
    stems: list[str] = []
    for k in range(len(syl) // 2, 0, -1):
        if syl[-k:] == syl[-2 * k : -k]:
            stems.append("".join(syl[:-k]))
    if len(syl) >= 3 and syl[0] == syl[1]:
        stems.append("".join(syl[1:]))
    return stems
