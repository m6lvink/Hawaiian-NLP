from itertools import islice, product
from pathlib import Path

from reo.generate.base import Candidate, dedupe
from reo.ortho import OKINA
from reo.phon import CONSONANTS, VOWELS

# ARPAbet --> Hawaiian (Parker Jones, Loanwords in Hawaiian; committee examples)
ARPA_CONSONANTS = {
    "P": "p",
    "B": "p",
    "T": "k",
    "D": "k",
    "K": "k",
    "G": "k",
    "CH": "k",
    "JH": "k",
    "SH": "k",
    "ZH": "k",
    "S": "k",
    "Z": "k",
    "TH": "k",
    "DH": "k",
    "F": "w",
    "V": "w",
    "HH": "h",
    "M": "m",
    "N": "n",
    "NG": "n",
    "L": "l",
    "R": "l",
    "W": "w",
    "Y": "i",
}
ARPA_VOWELS = {
    "AA": "a",
    "AE": "a",
    "AH": "a",
    "AO": "o",
    "AW": "au",
    "AY": "ai",
    "EH": "e",
    "ER": "a",
    "EY": "e",
    "IH": "i",
    "IY": "i",
    "OW": "o",
    "OY": "oi",
    "UH": "u",
    "UW": "u",
}
ARPA_VOWEL_VARIANTS = {"AA": ["o"], "AY": ["ae"], "EY": ["ei"], "ER": ["e"], "AE": ["e"]}

# spelling --> Hawaiian, digraphs first
SPELL_MAP = {
    "ch": "k",
    "sh": "k",
    "th": "k",
    "ph": "p",
    "ck": "k",
    "qu": "kw",
    "x": "kk",
    "b": "p",
    "c": "k",
    "d": "k",
    "f": "w",
    "g": "k",
    "j": "k",
    "q": "k",
    "r": "l",
    "s": "k",
    "t": "k",
    "v": "w",
    "y": "i",
    "z": "k",
}
SPELL_CONSONANT_VARIANTS = {"f": "p", "v": "p"}

ECHO_VOWELS = frozenset("ieu")
# epenthesis strategies: (medial, final) where "echo" copies the preceding i/e/u, else "a"
STRATEGIES = [("a", "a"), ("echo", "echo"), ("echo", "a")]
MAX_PER_STRATEGY = 12


def loadCmudict(path: Path) -> dict[str, list[list[str]]]:
    prons: dict[str, list[list[str]]] = {}
    with open(path, encoding="utf-8") as f:
        for line in f:
            if line.startswith(";;;"):
                continue
            word, _, arpa = line.partition(" ")
            word = word.split("(")[0]
            prons.setdefault(word, []).append([p.rstrip("012") for p in arpa.split()])
    return prons


def fromPronunciation(word: str, cmudict: dict[str, list[list[str]]]) -> list[Candidate]:
    out: list[Candidate] = []
    for arpa in cmudict.get(word.lower(), []):
        for segs in islice(_expandVariants(arpa), MAX_PER_STRATEGY):
            for form in _finishAll(segs):
                out.append(Candidate(form, 10, [word], f"from pronunciation /{' '.join(arpa)}/"))
    return dedupe([c for c in out if c.valid])


def fromSpelling(word: str) -> list[Candidate]:
    s = "".join(ch for ch in word.lower() if ch.isalpha())
    if not s:
        return []
    segs: list[str] = []
    i = 0
    while i < len(s):
        seg = s[i : i + 2] if s[i : i + 2] in SPELL_MAP else s[i]
        segs.append(SPELL_MAP.get(seg, seg))
        i += len(seg)
    variants = [segs]
    for idx, seg in enumerate(segs):
        src = s[idx] if idx < len(s) else ""
        if src in SPELL_CONSONANT_VARIANTS and seg == SPELL_MAP[src]:
            alt = list(segs)
            alt[idx] = SPELL_CONSONANT_VARIANTS[src]
            variants.append(alt)
    out = [
        Candidate(form, 10, [word], f"from spelling of {word}")
        for v in variants
        for form in _finishAll(list("".join(v)))
    ]
    return dedupe([c for c in out if c.valid])


def _expandVariants(arpa: list[str]):
    # lazy cartesian product so MAX_PER_STRATEGY caps the work, not just the output
    options = [
        [ARPA_VOWELS[p]] + ARPA_VOWEL_VARIANTS.get(p, [])
        if p in ARPA_VOWELS
        else [ARPA_CONSONANTS.get(p, "")]
        for p in arpa
    ]
    for combo in product(*options):
        yield list(combo)


def _finishAll(segs: list[str]) -> list[str]:
    chars = [ch for seg in segs for ch in seg if ch]
    collapsed: list[str] = []
    for ch in chars:
        if collapsed and collapsed[-1] == ch and ch in CONSONANTS:
            continue
        collapsed.append(ch)
    forms: list[str] = []
    for medial, final in STRATEGIES:
        form = "".join(_epenthesize(collapsed, medial, final))
        forms.append(OKINA + form if form and form[0] in VOWELS else form)
    return list(dict.fromkeys(forms))


def _epenthesize(chars: list[str], medial: str, final: str) -> list[str]:
    # break consonant clusters and final consonants with an inserted vowel
    out: list[str] = []
    for i, ch in enumerate(chars):
        out.append(ch)
        nextCh = chars[i + 1] if i + 1 < len(chars) else None
        if ch in CONSONANTS and nextCh is None:
            out.append(_echo(out) if final == "echo" else "a")
        elif ch in CONSONANTS and nextCh in CONSONANTS:
            out.append(_echo(out) if medial == "echo" else "a")
    return out


def _echo(soFar: list[str]) -> str:
    for ch in reversed(soFar):
        if ch in VOWELS:
            return ch if ch in ECHO_VOWELS else "a"
    return "a"
