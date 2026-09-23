from reo.generate.base import Candidate, dedupe
from reo.ortho import normalize
from reo.phon import VOWELS, syllabify

MIN_SYLLABLES = 2
MAX_SYLLABLES = 4


def compound(head: str, modifier: str) -> list[Candidate]:
    # G6: juxtaposition; Hawaiian is head-first (hale maʻi), the reverse reading is also offered
    a, b = normalize(head, lower=True), normalize(modifier, lower=True)
    return dedupe(
        [
            Candidate(a + b, 6, [a, b], f"{a} (head) + {b} (modifier)"),
            Candidate(b + a, 6, [b, a], f"{b} (head) + {a} (modifier)"),
        ]
    )


def blend(left: str, right: str) -> list[Candidate]:
    # G7: syllable prefix of left + syllable suffix of right; also elide a vowel at the seam
    a, b = normalize(left, lower=True), normalize(right, lower=True)
    try:
        sa, sb = syllabify(a), syllabify(b)
    except ValueError:
        return []
    out: list[Candidate] = []
    for i in range(1, len(sa) + 1):
        for j in range(0, len(sb)):
            head, tail = "".join(sa[:i]), "".join(sb[j:])
            if head + tail not in (a + b, a, b):
                out.append(Candidate(head + tail, 7, [a, b], f"{head}({a}) + {tail}({b})"))
            if head[-1] in VOWELS and tail[0] in VOWELS and len(head) > 1:
                why = f"{head}({a}) + {tail}({b}), final vowel elided"
                out.append(Candidate(head[:-1] + tail, 7, [a, b], why))
    return dedupe([c for c in out if c.valid and _inBounds(c)])


def _inBounds(c: Candidate) -> bool:
    return MIN_SYLLABLES <= c.syllableCount <= MAX_SYLLABLES
