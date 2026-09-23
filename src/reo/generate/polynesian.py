from itertools import product

from reo.generate.base import Candidate, dedupe
from reo.ortho import OKINA, normalize
from reo.phon import SHORT_VOWELS, lengthen

# broad surface correspondences into Hawaiian, digraphs first; a list marks an ambiguous
# reflex whose history cannot be read off the surface segment. These are candidate rules,
# not a reconstruction: irregular cognates (Māori whenua vs Hawaiian honua) will be missed.
CORRESPONDENCES: dict[str, dict[str, str | list[str]]] = {
    "ppn": {
        "ng": "n",
        "ŋ": "n",
        "q": "",
        "ʔ": "",
        OKINA: "",
        "t": "k",
        "k": OKINA,
        "f": "h",
        "s": "h",
        "h": "",
        "r": "l",
        "v": "w",
    },
    "mi": {"ng": "n", "wh": "h", "t": "k", "k": OKINA, "r": "l"},
    "ty": {"t": "k", OKINA: [OKINA, "n"], "f": "h", "r": "l", "v": "w"},
    "sm": {"g": "n", "t": "k", "k": OKINA, "f": "h", "s": "h", "r": "l", "v": "w"},
    "to": {
        "ng": "n",
        "t": "k",
        "k": OKINA,
        OKINA: "",
        "f": "h",
        "s": "h",
        "h": ["h", ""],
        "v": "w",
    },
    "rar": {"ng": "n", "t": "k", "k": OKINA, OKINA: [OKINA, "h", ""], "r": "l", "v": "w"},
}
LANG_NAMES = {
    "ppn": "Proto-Polynesian",
    "mi": "Māori",
    "ty": "Tahitian",
    "sm": "Samoan",
    "to": "Tongan",
    "rar": "Rarotongan",
}
MAX_VARIANTS = 16


def reflex(word: str, lang: str) -> list[Candidate]:
    # G9: rule-based Hawaiian reflex candidates of a cognate, plus the unchanged borrowing
    if lang not in CORRESPONDENCES:
        raise ValueError(f"unknown language code {lang}; use one of {', '.join(CORRESPONDENCES)}")
    rules = CORRESPONDENCES[lang]
    source = normalize(word, lower=True).lstrip("*")
    segments: list[list[str]] = []
    i = 0
    while i < len(source):
        seg = source[i : i + 2] if source[i : i + 2] in rules else source[i]
        mapped = rules.get(seg, seg)
        segments.append(mapped if isinstance(mapped, list) else [mapped])
        i += len(seg)
    forms: list[str] = []
    for combo in product(*segments):
        forms.append(_contract("".join(combo)))
        if len(forms) >= MAX_VARIANTS:
            break
    name = LANG_NAMES[lang]
    out: list[Candidate] = []
    for f in forms:
        why = f"rule-based reflex of {name} {word}"
        if f == source:
            why = f"{name} {word} unchanged (regular correspondences leave it as is)"
        out.append(Candidate(f, 9, [f"{lang}:{word}"], why))
    if source not in forms:
        out.append(Candidate(source, 9, [f"{lang}:{word}"], f"{name} {word} borrowed unchanged"))
    if len(segments) and sum(len(s) for s in segments) > MAX_VARIANTS:
        out = [c.withScores({"truncated": 1.0}) for c in out]
    return dedupe([c for c in out if c.valid])


def _contract(form: str) -> str:
    # identical short vowels left adjacent by consonant loss merge into one long vowel
    # (*taqane > kāne)
    out: list[str] = []
    for ch in form:
        if out and ch in SHORT_VOWELS and out[-1] == ch:
            out[-1] = lengthen(ch)
        else:
            out.append(ch)
    return "".join(out)
