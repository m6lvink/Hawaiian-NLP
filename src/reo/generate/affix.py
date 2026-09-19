from reo.generate.base import Candidate, dedupe
from reo.ortho import normalize

PREFIXES = {
    "hoʻo": "causative (to cause / make)",
    "kālai": "-ology, scientific study of",
}
SUFFIXES = {
    "ʻia": "passive",
    "na": "nominalizer (verb -> noun)",
    "hia": "stative / resultative",
}


def affix(word: str) -> list[Candidate]:
    # G4: prefix, suffix, and prefix+suffix combinations on an existing word
    base = normalize(word, lower=True)
    out: list[Candidate] = []
    for p, meaning in PREFIXES.items():
        out.append(Candidate(p + base, 4, [p + "-", base], f"{p}- ({meaning}) + {base}"))
    for s, meaning in SUFFIXES.items():
        out.append(Candidate(base + s, 4, [base, "-" + s], f"{base} + -{s} ({meaning})"))
    for s, sMeaning in SUFFIXES.items():
        form = "hoʻo" + base + s
        out.append(
            Candidate(form, 4, ["hoʻo-", base, "-" + s], f"hoʻo- + {base} + -{s} ({sMeaning})")
        )
    return dedupe(out)
