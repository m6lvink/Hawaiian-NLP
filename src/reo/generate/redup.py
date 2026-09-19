from reo.generate.base import Candidate, dedupe
from reo.ortho import normalize
from reo.phon import syllabify


def reduplicate(word: str) -> list[Candidate]:
    # G3: full (holo -> holoholo), initial syllable (hoki -> hohoki), final two (ulia -> ulialia)
    base = normalize(word, lower=True)
    try:
        syl = syllabify(base)
    except ValueError:
        return []
    out = [Candidate(base + base, 3, [base], f"full reduplication of {base}")]
    if len(syl) >= 2:
        out.append(Candidate(syl[0] + base, 3, [base], f"initial syllable of {base} repeated"))
        tail = "".join(syl[-2:])
        out.append(Candidate(base + tail, 3, [base], f"final two syllables of {base} repeated"))
    if len(syl) >= 3:
        short = "".join(syl[-2:])
        out.append(
            Candidate(short + short, 3, [base], f"{base} shortened to {short}, then reduplicated")
        )
    return dedupe([c for c in out if c.form != base])
