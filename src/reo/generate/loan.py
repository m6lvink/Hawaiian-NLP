from itertools import islice, product
from pathlib import Path

from reo.generate.base import Candidate, dedupe
from reo.ortho import OKINA
from reo.phon import CONSONANTS, VOWELS, lengthen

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

ECHO_VOWELS = frozenset("ieu")
# epenthesis strategies: (medial, final) where "echo" copies the preceding i/e/u, else "a"
# final "i" is also attested after k/p (lāpaki, palaki, kāpiki)
STRATEGIES = [("a", "a"), ("echo", "echo"), ("echo", "a"), ("a", "i"), ("echo", "i")]
MAX_SEGMENT_VARIANTS = 8
MAX_CANDIDATES = 40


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
        bare = [p.rstrip("012") for p in arpa]
        stressed = next((i for i, p in enumerate(arpa) if p.endswith("1")), None)
        options = [
            ARPA_VOWELS[p] if p in ARPA_VOWELS else ARPA_CONSONANTS.get(p, [""]) for p in bare
        ]
        why = f"from pronunciation /{' '.join(bare)}/"
        for segs in islice(product(*options), MAX_SEGMENT_VARIANTS):
            alts = _nonPrimary(segs, options)
            for form, prior in _finishAll(list(segs), alts):
                out.append(Candidate(form, 10, [word], why, {"prior": prior}))
            if stressed is not None:
                longSegs = list(segs)
                longSegs[stressed] = lengthen(longSegs[stressed][0]) + longSegs[stressed][1:]
                for form, prior in _finishAll(longSegs, alts + 1):
                    out.append(
                        Candidate(form, 10, [word], why + ", stressed vowel long", {"prior": prior})
                    )
    return dedupe([c for c in out if c.valid])[:MAX_CANDIDATES]


def fromSpelling(word: str) -> list[Candidate]:
    s = "".join(ch for ch in word.lower() if ch.isalpha())
    if not s:
        return []
    options: list[list[str]] = []
    i = 0
    while i < len(s):
        seg = s[i : i + 2] if s[i : i + 2] in SPELL_MAP else s[i]
        options.append(SPELL_MAP.get(seg, [seg]))
        i += len(seg)
    out = [
        Candidate(form, 10, [word], f"from spelling of {word}", {"prior": prior})
        for segs in islice(product(*options), MAX_SEGMENT_VARIANTS)
        for form, prior in _finishAll(list(segs), _nonPrimary(segs, options))
    ]
    return dedupe([c for c in out if c.valid])[:MAX_CANDIDATES]


def _nonPrimary(segs, options: list[list[str]]) -> int:
    # how many segments used an alternative rather than the first (default) mapping
    return sum(1 for s, o in zip(segs, options, strict=False) if o and s != o[0])


def _finishAll(segs: list[str], alts: int = 0) -> list[tuple[str, float]]:
    # returns (form, prior); the prior prefers default mappings and the default strategy
    chars = [ch for seg in segs for ch in seg if ch]
    collapsed: list[str] = []
    for ch in chars:
        if collapsed and collapsed[-1] == ch and ch in CONSONANTS:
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
        if ch in CONSONANTS and nextCh is None:
            out.append(_echo(out) if final == "echo" else final)
        elif ch in CONSONANTS and nextCh in CONSONANTS:
            out.append(_echo(out) if medial == "echo" else medial)
    return out


def _echo(soFar: list[str]) -> str:
    for ch in reversed(soFar):
        if ch in VOWELS:
            return ch if ch in ECHO_VOWELS else "a"
    return "a"
