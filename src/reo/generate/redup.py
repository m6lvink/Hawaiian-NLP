from reo.generate.affix import causative
from reo.generate.base import Candidate, dedupe
from reo.ortho import normalize
from reo.phon import VOWELS, syllabify

CAUSATIVE_PREFIXES = ("hoʻo", "hoʻ", "hō")


def reduplicate(word: str) -> list[Candidate]:
    # G3: full (holo -> holoholo), initial CV (pau -> papau), initial syllable (hoki -> hohoki),
    # final two syllables (ulia -> ulialia); a causative prefix is set aside and re-added
    base = normalize(word, lower=True)
    prefix, stem = _splitCausative(base)
    try:
        syl = syllabify(stem)
    except ValueError:
        return []
    forms: list[tuple[str, str]] = [(stem + stem, f"full reduplication of {stem}")]
    cv = _initialCv(syl[0])
    if cv != syl[0]:
        forms.append((cv + stem, f"initial CV of {stem} repeated"))
    if len(syl) >= 2:
        forms.append((syl[0] + stem, f"initial syllable of {stem} repeated"))
    # stems that already end in a repeated syllable or pair (mākaukau) are not doubled again
    alreadyDoubled = (len(syl) >= 3 and syl[-1] == syl[-2]) or (
        len(syl) >= 4 and syl[-2:] == syl[-4:-2]
    )
    if len(syl) >= 2 and not alreadyDoubled:
        tail = "".join(syl[-2:])
        forms.append((stem + tail, f"final two syllables of {stem} repeated"))
    if len(syl) >= 3 and not alreadyDoubled:
        short = "".join(syl[-2:])
        forms.append((short + short, f"{stem} shortened to {short}, then reduplicated"))
    out = []
    for form, why in forms:
        if form == stem:
            continue
        if prefix:
            for caus in causative(form):
                out.append(Candidate(caus, 3, [base], f"{why}, causative restored"))
        else:
            out.append(Candidate(form, 3, [base], why))
    return dedupe([c for c in out if c.valid])


def _splitCausative(word: str) -> tuple[str, str]:
    for p in CAUSATIVE_PREFIXES:
        if word.startswith(p) and len(word) > len(p) + 2:
            return p, word[len(p) :]
    return "", word


def _initialCv(syllable: str) -> str:
    # first consonant (if any) plus first vowel only: "pau" -> "pa"
    onset = "" if syllable[0] in VOWELS else syllable[0]
    nucleus = syllable[len(onset) :]
    return onset + nucleus[0]
