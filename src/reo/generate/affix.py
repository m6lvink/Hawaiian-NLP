from reo.generate.base import Candidate, dedupe
from reo.ortho import LONG_TO_SHORT, OKINA, normalize
from reo.phon import LONG_VOWELS, SHORT_VOWELS, VOWELS, lengthen

PREFIXES = {
    "kālai": "-ology, scientific study of",
}
SUFFIXES = {
    "na": "nominalizer (verb -> noun)",
    "hia": "stative / resultative",
}
PASSIVE = "ʻia"


def causative(base: str) -> list[str]:
    """Return the hoʻo- causative form(s) of a base word."""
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


def uncausative(word: str) -> list[str]:
    """Undo causative() and return the possible base words, most likely first.

    Returns an empty list if the word is not a causative.
    """
    # hō- counts only before an ʻokina (hōʻike), never bare (hōkū); hoʻ+V̄ hides ala, ʻala, āla, ʻāla
    if word.startswith("hoʻo") and len(word) > 5:
        return [word[4:]]
    if word.startswith("hōʻ") and len(word) > 3 and word[3] in VOWELS:
        return [word[2:]]
    if word.startswith("hoʻ") and len(word) > 3 and word[3] in LONG_VOWELS:
        long = word[3:]
        short = long[0].translate(LONG_TO_SHORT) + long[1:]
        return [short, OKINA + short, long, OKINA + long]
    return []


def affix(word: str, pos_class: str | None = None) -> list[Candidate]:
    """Build G4 candidates for a Hawaiian word: causative, prefixes, suffixes and combinations.

    The passive ʻia stays a separate word and is skipped for nouns.
    """
    base = normalize(word, lower=True)
    out: list[Candidate] = []
    for form in causative(base):
        out.append(Candidate(form, 4, ["hoʻo-", base], f"causative of {base}"))
    for p, meaning in PREFIXES.items():
        out.append(Candidate(p + base, 4, [p + "-", base], f"{p}- ({meaning}) + {base}"))
    if pos_class != "kikino":
        out.append(
            Candidate(f"{base} {PASSIVE}", 4, [base, PASSIVE], f"{base} + ʻia (passive particle)")
        )
    for s, meaning in SUFFIXES.items():
        out.append(Candidate(base + s, 4, [base, "-" + s], f"{base} + -{s} ({meaning})"))
        for caus in causative(base):
            why = f"causative of {base} + -{s} ({meaning})"
            out.append(Candidate(caus + s, 4, ["hoʻo-", base, "-" + s], why))
    return dedupe(out)
