from reo.generate.base import Candidate, dedupe
from reo.ortho import OKINA, normalize
from reo.phon import SHORT_VOWELS, VOWELS, lengthen

PREFIXES = {
    "kālai": "-ology, scientific study of",
}
SUFFIXES = {
    "na": "nominalizer (verb -> noun)",
    "hia": "stative / resultative",
}
PASSIVE = "ʻia"


def causative(base: str) -> list[str]:
    # hoʻo- allomorphy: hoʻo+C (hoʻomaʻemaʻe), hoʻ+V̄ (ala > hoʻāla, emi > hoʻēmi),
    # ʻ-initial base: hō+ʻ (ʻike > hōʻike) or hoʻ+V̄ when the vowel is already long (ʻā > hoʻā)
    first = base[0]
    if first in SHORT_VOWELS:
        return ["hoʻ" + lengthen(first) + base[1:]]
    if first in VOWELS:
        return ["hoʻ" + base]
    if first == OKINA:
        forms = ["hō" + base]
        if len(base) > 1 and base[1] in SHORT_VOWELS:
            forms.append("hoʻ" + lengthen(base[1]) + base[2:])
        elif len(base) > 1:
            forms.append("hoʻ" + base[1:])
        return forms
    return ["hoʻo" + base]


def affix(word: str, posClass: str | None = None) -> list[Candidate]:
    # G4: causative, prefixes, suffixes, and combinations; ʻia stays a separate particle
    base = normalize(word, lower=True)
    out: list[Candidate] = []
    for form in causative(base):
        out.append(Candidate(form, 4, ["hoʻo-", base], f"causative of {base}"))
    for p, meaning in PREFIXES.items():
        out.append(Candidate(p + base, 4, [p + "-", base], f"{p}- ({meaning}) + {base}"))
    if posClass != "kikino":
        out.append(
            Candidate(f"{base} {PASSIVE}", 4, [base, PASSIVE], f"{base} + ʻia (passive particle)")
        )
    for s, meaning in SUFFIXES.items():
        out.append(Candidate(base + s, 4, [base, "-" + s], f"{base} + -{s} ({meaning})"))
        for caus in causative(base):
            why = f"causative of {base} + -{s} ({meaning})"
            out.append(Candidate(caus + s, 4, ["hoʻo-", base, "-" + s], why))
    return dedupe(out)
