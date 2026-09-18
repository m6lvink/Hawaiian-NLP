import unicodedata

OKINA = "ʻ"

# apostrophe-like glyphs seen in the wild for the okina --> canonical U+02BB
OKINA_VARIANTS = "'‘’ʼ`´"

LONG_TO_SHORT = str.maketrans("āēīōūĀĒĪŌŪ", "aeiouAEIOU")

_okinaTable = str.maketrans({c: OKINA for c in OKINA_VARIANTS})


def normalize(text: str, lower: bool = False) -> str:
    out = unicodedata.normalize("NFC", text.translate(_okinaTable))
    return out.lower() if lower else out


def stripDiacritics(text: str) -> str:
    # modern spelling --> traditional spelling (no okina, no kahako)
    return normalize(text).replace(OKINA, "").translate(LONG_TO_SHORT)


def hasDiacritics(text: str) -> bool:
    return stripDiacritics(text) != normalize(text)


def isTraditional(text: str) -> bool:
    return not hasDiacritics(text)
