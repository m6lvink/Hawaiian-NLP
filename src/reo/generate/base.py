from dataclasses import dataclass, field, replace

from reo.phon import is_valid_hawaiian, mora_count, syllabify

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
MAX_MERGED = 2  # other ways the same form was reached ('routes' counts them)


@dataclass
class Candidate:
    """One suggested word, the guideline that made it, its parts and the reason it was suggested."""

    form: str
    guideline: int
    components: list[str]
    rationale: str
    scores: dict[str, float] = field(default_factory=dict)
    niihau: bool = False  # form uses the extended t/s alphabet

    @property
    def valid(self) -> bool:
        """True if the form is well-formed Hawaiian with at least two moras."""
        if not is_valid_hawaiian(self.form, allow_niihau=self.niihau, strict=True):
            return False
        return mora_count(self.form, allow_niihau=self.niihau) >= MIN_MORAS

    @property
    def syllable_count(self) -> int:
        return len(syllabify(self.form, allow_niihau=self.niihau)) if self.valid else 0

    @property
    def guideline_name(self) -> str:
        return GUIDELINE_NAMES.get(self.guideline, "unknown")

    def with_scores(self, scores: dict[str, float]) -> "Candidate":
        return replace(self, scores={**self.scores, **scores})


def dedupe(candidates: list[Candidate]) -> list[Candidate]:
    """Merge candidates that reached the same form.

    The first one is kept and the other routes are added to its rationale.
    """
    by_form: dict[str, Candidate] = {}
    for c in candidates:
        if c.form not in by_form:
            by_form[c.form] = c
        elif c.rationale and c.rationale not in by_form[c.form].rationale:
            first = by_form[c.form]
            extra = first.rationale.count("; also ")
            merged = (
                first.rationale if extra >= MAX_MERGED else f"{first.rationale}; also {c.rationale}"
            )
            by_form[c.form] = replace(
                first,
                rationale=merged,
                scores={**c.scores, **first.scores, "routes": float(extra + 2)},
            )
    return list(by_form.values())
