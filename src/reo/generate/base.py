from dataclasses import dataclass, field, replace

from reo.phon import isValidHawaiian, moraCount, syllabify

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
MIN_MORAS = 2
MAX_MERGED = 2  # extra rationales kept per form; 'routes' counts them all


@dataclass
class Candidate:
    form: str
    guideline: int
    components: list[str]
    rationale: str
    scores: dict[str, float] = field(default_factory=dict)
    niihau: bool = False  # form uses the extended t/s alphabet

    @property
    def valid(self) -> bool:
        # well-formed and at least two moras; single-mora forms are never proposable
        if not isValidHawaiian(self.form, allowNiihau=self.niihau, strict=True):
            return False
        return moraCount(self.form, allowNiihau=self.niihau) >= MIN_MORAS

    @property
    def syllableCount(self) -> int:
        return len(syllabify(self.form, allowNiihau=self.niihau)) if self.valid else 0

    @property
    def guidelineName(self) -> str:
        return GUIDELINE_NAMES.get(self.guideline, "unknown")

    def withScores(self, scores: dict[str, float]) -> "Candidate":
        return replace(self, scores={**self.scores, **scores})


def dedupe(candidates: list[Candidate]) -> list[Candidate]:
    # same form from several routes: keep the first, fold the other rationales into it
    byForm: dict[str, Candidate] = {}
    for c in candidates:
        if c.form not in byForm:
            byForm[c.form] = c
        elif c.rationale and c.rationale not in byForm[c.form].rationale:
            first = byForm[c.form]
            extra = first.rationale.count("; also ")
            merged = (
                first.rationale if extra >= MAX_MERGED else f"{first.rationale}; also {c.rationale}"
            )
            byForm[c.form] = replace(
                first,
                rationale=merged,
                scores={**c.scores, **first.scores, "routes": float(extra + 2)},
            )
    return list(byForm.values())
