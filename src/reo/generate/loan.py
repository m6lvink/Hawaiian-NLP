from collections.abc import Iterator
from itertools import chain, combinations, islice, product
from pathlib import Path

from reo.generate.base import Candidate, dedupe
from reo.ortho import OKINA
from reo.phon import EXTENDED_CONSONANTS, VOWELS, lengthen

# ARPAbet --> Hawaiian (Parker Jones, Loanwords in Hawaiian; committee examples).
# A list gives the attested alternatives: /f/ -> p or w, /s/ -> k or h, /sh/ -> h or k.
ARPA_CONSONANTS: dict[str, list[str]] = {
    "P": ["p"],
    "B": ["p"],
    "T": ["k"],
    "D": ["k"],
    "K": ["k"],
    "G": ["k"],
    "CH": ["k"],
    "JH": ["k"],
    "SH": ["h", "k"],
    "ZH": ["k"],
    "S": ["k", "h"],
    "Z": ["k"],
    "TH": ["k"],
    "DH": ["k"],
    "F": ["p", "w"],
    "V": ["w", "p"],
    "HH": ["h"],
    "M": ["m"],
    "N": ["n"],
    "NG": ["n"],
    "L": ["l"],
    "R": ["l"],
    "W": ["w"],
    "Y": ["i"],
}
ARPA_VOWELS: dict[str, list[str]] = {
    "AA": ["a", "o"],
    "AE": ["a", "e"],
    "AH": ["a"],
    "AO": ["o"],
    "AW": ["au"],
    "AY": ["ai", "ae"],
    "EH": ["e"],
    "ER": ["a", "e"],
    "EY": ["e", "ei"],
    "IH": ["i"],
    "IY": ["i"],
    "OW": ["o"],
    "OY": ["oi"],
    "UH": ["u"],
    "UW": ["u"],
}

# spelling --> Hawaiian, digraphs first; lists again give attested alternatives
SPELL_MAP: dict[str, list[str]] = {
    "ch": ["k"],
    "sh": ["h", "k"],
    "th": ["k"],
    "ph": ["p"],
    "ck": ["k"],
    "qu": ["kw"],
    "x": ["k"],
    "b": ["p"],
    "c": ["k"],
    "d": ["k"],
    "f": ["p", "w"],
    "g": ["k"],
    "j": ["k"],
    "q": ["k"],
    "r": ["l"],
    "s": ["k", "h"],
    "t": ["k"],
    "v": ["w", "p"],
    "y": ["i"],
    "z": ["k"],
}

# extended-alphabet loans keep t and s (tanika) and schwa can surface as e (ʻokikene); these
# widen the classic maps as a second budgeted stream so they never evict classic candidates
EXTENDED_ARPA: dict[str, list[str]] = {"T": ["t"], "S": ["s"], "AH": ["e"]}
EXTENDED_SPELL: dict[str, list[str]] = {"t": ["t"], "s": ["s"]}

ECHO_VOWELS = frozenset("ieu")
# epenthesis strategies: (medial, final) where "echo" copies the preceding i/e/u, else "a"
# final "i" is also attested after k/p (lāpaki, palaki, kāpiki)
STRATEGIES = [("a", "a"), ("echo", "echo"), ("echo", "a"), ("a", "i"), ("echo", "i")]
MAX_SEGMENT_VARIANTS = 8
MAX_CANDIDATES = 40  # per spelling, and per pronunciation


def loadCmudict(path: Path) -> dict[str, list[list[str]]]:
    prons: dict[str, list[list[str]]] = {}
    with open(path, encoding="utf-8") as f:
        for line in f:
            if line.startswith(";;;"):
                continue
            word, _, arpa = line.partition(" ")
            word = word.split("(")[0]
            prons.setdefault(word, []).append(arpa.split())
    return prons


def fromPronunciation(word: str, cmudict: dict[str, list[list[str]]]) -> list[Candidate]:
    # stress digits are kept: the primary-stressed vowel also yields a kahakō variant (lāpaki)
    out: list[Candidate] = []
    for arpa in cmudict.get(word.lower(), []):
        pron: list[Candidate] = []
        bare = [p.rstrip("012") for p in arpa]
        stressed = next((i for i, p in enumerate(arpa) if p.endswith("1")), None)
        options = [
            ARPA_VOWELS[p] if p in ARPA_VOWELS else ARPA_CONSONANTS.get(p, [""]) for p in bare
        ]
        widened = [o + EXTENDED_ARPA.get(p, []) for o, p in zip(options, bare, strict=True)]
        why = f"from pronunciation /{' '.join(bare)}/"
        for segs in _segmentVariants(options, widened):
            alts = _nonPrimary(segs, widened)
            for form, prior in _finishAll(list(segs), alts):
                pron.append(_loan(form, word, why, prior))
            if stressed is not None:
                longSegs = list(segs)
                longSegs[stressed] = lengthen(longSegs[stressed][0]) + longSegs[stressed][1:]
                for form, prior in _finishAll(longSegs, alts + 1):
                    pron.append(_loan(form, word, why + ", stressed vowel long", prior))
        # cap each pronunciation on its own so the first cannot starve the rest
        out += dedupe([c for c in pron if c.valid])[:MAX_CANDIDATES]
    return dedupe(out)


def fromSpelling(word: str) -> list[Candidate]:
    s = "".join(ch for ch in word.lower() if ch.isalpha())
    if not s:
        return []
    options: list[list[str]] = []
    widened: list[list[str]] = []
    i = 0
    while i < len(s):
        seg = s[i : i + 2] if s[i : i + 2] in SPELL_MAP else s[i]
        options.append(SPELL_MAP.get(seg, [seg]))
        widened.append(options[-1] + EXTENDED_SPELL.get(seg, []))
        i += len(seg)
    out = [
        _loan(form, word, f"from spelling of {word}", prior)
        for segs in _segmentVariants(options, widened)
        for form, prior in _finishAll(list(segs), _nonPrimary(segs, widened))
    ]
    return dedupe([c for c in out if c.valid])[:MAX_CANDIDATES]


def _segmentVariants(classic: list[list[str]], widened: list[list[str]]) -> list[tuple[str, ...]]:
    # classic product stream first, then the widened space by substitution count, each on its
    # own budget --> extended variants never evict a classic candidate
    first = islice(product(*classic), MAX_SEGMENT_VARIANTS)
    second = islice(_variants(widened), MAX_SEGMENT_VARIANTS)
    return list(dict.fromkeys(chain(first, second)))


def _variants(options: list[list[str]]) -> Iterator[tuple[str, ...]]:
    # default first, then single substitutions, then pairs... (plain product order only varies
    # the last segments); a budget may still cut off late singles on long words
    alt = [i for i, o in enumerate(options) if len(o) > 1]
    for level in range(len(alt) + 1):
        for positions in combinations(alt, level):
            chosen = set(positions)
            yield from product(*[o[1:] if i in chosen else o[:1] for i, o in enumerate(options)])


def _loan(form: str, word: str, why: str, prior: float) -> Candidate:
    niihau = any(ch in "ts" for ch in form)
    return Candidate(form, 10, [word], why, {"prior": prior}, niihau=niihau)


def _nonPrimary(segs, options: list[list[str]]) -> int:
    # how many segments used an alternative rather than the first (default) mapping
    return sum(1 for s, o in zip(segs, options, strict=False) if o and s != o[0])


def _finishAll(segs: list[str], alts: int = 0) -> list[tuple[str, float]]:
    # returns (form, prior); the prior prefers default mappings and the default strategy
    chars = [ch for seg in segs for ch in seg if ch]
    collapsed: list[str] = []
    for ch in chars:
        if collapsed and collapsed[-1] == ch and ch in EXTENDED_CONSONANTS:
            continue
        collapsed.append(ch)
    forms: dict[str, float] = {}
    for idx, (medial, final) in enumerate(STRATEGIES):
        form = "".join(_epenthesize(collapsed, medial, final))
        form = OKINA + form if form and form[0] in VOWELS else form
        forms.setdefault(form, 1 / (1 + alts + 0.5 * idx))
    return list(forms.items())


def _epenthesize(chars: list[str], medial: str, final: str) -> list[str]:
    # break consonant clusters and final consonants with an inserted vowel
    out: list[str] = []
    for i, ch in enumerate(chars):
        out.append(ch)
        nextCh = chars[i + 1] if i + 1 < len(chars) else None
        if ch in EXTENDED_CONSONANTS and nextCh is None:
            out.append(_echo(out) if final == "echo" else final)
        elif ch in EXTENDED_CONSONANTS and nextCh in EXTENDED_CONSONANTS:
            out.append(_echo(out) if medial == "echo" else medial)
    return out


def _echo(soFar: list[str]) -> str:
    for ch in reversed(soFar):
        if ch in VOWELS:
            return ch if ch in ECHO_VOWELS else "a"
    return "a"
