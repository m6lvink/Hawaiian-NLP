from pathlib import Path

from reo.ortho import normalize, strip_diacritics

SOURCE = "hawcorpus"


def load_freq_list(path: Path) -> list[tuple[str, str, int]]:
    """Read the HawCorpus frequency list into (word, traditional spelling, count) rows."""
    rows: list[tuple[str, str, int]] = []
    with open(path, encoding="utf-8") as f:
        for line in f:
            parts = line.rstrip("\n").split("\t")
            if len(parts) != 2 or not parts[0].isdigit():
                continue
            word = normalize(parts[1], lower=True)
            rows.append((word, strip_diacritics(word), int(parts[0])))
    return rows
