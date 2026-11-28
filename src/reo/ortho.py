import unicodedata

OKINA = "ʻ"

# other apostrophe characters people type for the okina --> U+02BB
OKINA_VARIANTS = "'‘’ʼ`´"

LONG_TO_SHORT = str.maketrans("āēīōūĀĒĪŌŪ", "aeiouAEIOU")

_okina_table = str.maketrans({c: OKINA for c in OKINA_VARIANTS})


def normalize(text: str, lower: bool = False) -> str:
    """Put text in NFC form and turn any apostrophe typed for the ʻokina into U+02BB."""
    out = unicodedata.normalize("NFC", text.translate(_okina_table))
    return out.lower() if lower else out


def strip_diacritics(text: str) -> str:
    """Convert modern spelling to traditional spelling (no ʻokina, no kahakō)."""
    return normalize(text).replace(OKINA, "").translate(LONG_TO_SHORT)


def has_diacritics(text: str) -> bool:
    return strip_diacritics(text) != normalize(text)


def is_traditional(text: str) -> bool:
    return not has_diacritics(text)
