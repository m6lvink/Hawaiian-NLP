from dataclasses import dataclass, field

from reo.phon import isValidHawaiian, syllabify

GUIDELINE_NAMES = {
    1: "minor spelling change",
    2: "native speaker usage",
    3: "reduplication",
    4: "affixation",
    5: "descriptive phrase",
    6: "compounding",
    7: "compounding with shortening",
    8: "meaning extension",
    9: "Polynesian borrowing",
    10: "Hawaiianized loanword",
}


@dataclass
class Candidate:
    form: str
    guideline: int
    components: list[str]
    rationale: str
    scores: dict[str, float] = field(default_factory=dict)

    @property
    def valid(self) -> bool:
        return isValidHawaiian(self.form)

    @property
    def syllableCount(self) -> int:
        return len(syllabify(self.form)) if self.valid else 0

    @property
    def guidelineName(self) -> str:
        return GUIDELINE_NAMES.get(self.guideline, "unknown")


def dedupe(candidates: list[Candidate]) -> list[Candidate]:
    seen: set[str] = set()
    out: list[Candidate] = []
    for c in candidates:
        if c.form not in seen:
            seen.add(c.form)
            out.append(c)
    return out
