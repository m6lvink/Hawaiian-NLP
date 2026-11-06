import sqlite3
from dataclasses import dataclass, field

from reo.generate.affix import uncausative
from reo.lexicon import store
from reo.lexicon.schema import Entry
from reo.ortho import normalize, stripDiacritics
from reo.phon import moraCount, syllabify

PREFIXES = ["kālai"]
SUFFIXES = ["ʻia", "hia", "ana", "na"]
MIN_STEM_MORAS = 2


@dataclass
class ExistsReport:
    query: str
    queryTs: str
    exact: list[Entry] = field(default_factory=list)
    sameSpellingTs: list[Entry] = field(default_factory=list)
    nearMiss: list[Entry] = field(default_factory=list)
    stems: dict[str, list[Entry]] = field(default_factory=dict)
    corpusCount: int = 0  # all spellings sharing the traditional form
    corpusExact: int = 0  # this exact modern spelling

    @property
    def found(self) -> bool:
        return bool(self.exact or self.sameSpellingTs)


def lookup(conn: sqlite3.Connection, word: str, nearMiss: bool = True) -> ExistsReport:
    query = normalize(word, lower=True)
    queryTs = stripDiacritics(query)
    report = ExistsReport(query=query, queryTs=queryTs)
    report.exact = store.findByHeadword(conn, query)
    report.sameSpellingTs = [
        e for e in store.findByTs(conn, queryTs) if e.headword.lower() != query
    ]
    if nearMiss:
        report.nearMiss = _nearMisses(conn, queryTs)
    seenTs: set[str] = set()
    for stem in candidateStems(query):
        stemTs = stripDiacritics(stem)
        if stemTs in seenTs:
            continue  # lookup is diacritic-insensitive (ala, ʻala) --> one section per spelling
        seenTs.add(stemTs)
        hits = store.findByTs(conn, stemTs)
        if hits:
            report.stems[stem] = hits
    report.corpusCount = store.frequency(conn, queryTs)
    report.corpusExact = store.frequencyExact(conn, query)
    return report


def candidateStems(word: str) -> list[str]:
    # strip productive affixes and collapse full reduplication --> possible base forms
    stems: list[str] = uncausative(word)
    for p in PREFIXES:
        if word.startswith(p) and len(word) > len(p) + 1:
            stems.append(word[len(p) :])
    for s in SUFFIXES:
        if word.endswith(s) and len(word) > len(s) + 1:
            stems.append(word[: -len(s)])
    stems.extend(reduplicationStems(word))
    return [s for s in dict.fromkeys(stems) if _usableStem(s)]


def _usableStem(stem: str) -> bool:
    try:
        return moraCount(stem) >= MIN_STEM_MORAS
    except ValueError:
        return False


MIN_NEAR_MISS_LEN = 4
MAX_NEAR_MISS = 15


def _nearMisses(conn: sqlite3.Connection, queryTs: str, maxDistance: int = 1) -> list[Entry]:
    # short words have too many neighbours to be useful --> skip
    hits: list[Entry] = []
    if len(queryTs) < MIN_NEAR_MISS_LEN:
        return hits
    for ts in store.allHeadwordsTs(conn):
        if ts != queryTs and abs(len(ts) - len(queryTs)) <= maxDistance:
            if editDistance(ts, queryTs) <= maxDistance:
                hits.extend(store.findByTs(conn, ts))
    return hits[:MAX_NEAR_MISS]


def editDistance(a: str, b: str) -> int:
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        cur = [i]
        for j, cb in enumerate(b, 1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (ca != cb)))
        prev = cur
    return prev[-1]


def reduplicationStems(word: str) -> list[str]:
    # full (maʻe -> maʻemaʻe) and partial (ulia -> ulialia) reduplication collapse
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
