from pydantic import BaseModel, Field

# Mamaka Kaiao word classes
HAMANI = "hamani"  # transitive verb
HEHELE = "hehele"  # intransitive verb
AANO = "ʻaʻano"  # stative verb
KIKINO = "kikino"  # common noun
IOA = "iʻoa"  # proper noun


class Sense(BaseModel):
    """One meaning of an entry, with its English gloss."""

    gloss: str
    tags: list[str] = Field(default_factory=list)
    stratum: str = "native"  # native | extended (Ni'ihau t/s) | other (fails phonotactics)
    source_id: str | None = None
    examples: list[str] = Field(default_factory=list)


class Entry(BaseModel):
    """One dictionary headword with its spellings, word class and senses."""

    headword: str
    headword_ts: str
    syllables: list[str] = Field(default_factory=list)
    pos: str
    pos_class: str | None = None
    senses: list[Sense] = Field(default_factory=list)
    source: str
    year: int | None = None
    etymology: str | None = None
    derivation: str | None = None
    tags: list[str] = Field(default_factory=list)
    stratum: str = "native"  # native | extended (Ni'ihau t/s) | other (fails phonotactics)
    source_id: str | None = None
