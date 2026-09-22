from reo.generate.base import Candidate, dedupe
from reo.ortho import OKINA, normalize

# ordered digraph-first correspondences into Hawaiian; a list value means ambiguous reflex
CORRESPONDENCES: dict[str, dict[str, str | list[str]]] = {
    "ppn": {
        "q": "",
        "ng": "n",
        "ŋ": "n",
        "t": "k",
        "k": OKINA,
        "ʔ": "",
        "f": "h",
        "s": "h",
        "h": "",
        "r": "l",
        "v": "w",
    },
    "mi": {"ng": "n", "wh": "h", "t": "k", "k": OKINA, "r": "l"},
    "ty": {"t": "k", OKINA: [OKINA, "n"], "f": "h", "r": "l", "v": "w"},
    "sm": {"g": "n", "t": "k", "k": OKINA, "f": "h", "s": "h", "r": "l", "v": "w"},
    "to": {"ng": "n", "t": "k", "k": OKINA, OKINA: "", "f": "h", "s": "h", "h": "", "v": "w"},
    "rar": {"ng": "n", "t": "k", "k": OKINA, "r": "l", "v": "w"},
}
LANG_NAMES = {
    "ppn": "Proto-Polynesian",
    "mi": "Māori",
    "ty": "Tahitian",
    "sm": "Samoan",
    "to": "Tongan",
    "rar": "Rarotongan",
}


def reflex(word: str, lang: str) -> list[Candidate]:
    # G9: regular Hawaiian reflex of a cognate; ambiguous segments fan out into variants
    if lang not in CORRESPONDENCES:
        raise ValueError(f"unknown language code {lang}; use one of {', '.join(CORRESPONDENCES)}")
    rules = CORRESPONDENCES[lang]
    source = normalize(word, lower=True).lstrip("*")
    forms = [""]
    i = 0
    while i < len(source):
        seg = source[i : i + 2] if source[i : i + 2] in rules else source[i]
        mapped = rules.get(seg, seg)
        options = mapped if isinstance(mapped, list) else [mapped]
        forms = [f + o for f in forms for o in options]
        i += len(seg)
    out = [
        Candidate(f, 9, [f"{lang}:{word}"], f"regular reflex of {LANG_NAMES[lang]} {word}")
        for f in forms
    ]
    borrowed = Candidate(
        source, 9, [f"{lang}:{word}"], f"{LANG_NAMES[lang]} {word} borrowed unchanged"
    )
    return dedupe([c for c in out + [borrowed] if c.valid])
