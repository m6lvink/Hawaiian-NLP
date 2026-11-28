from reo.ortho import OKINA, normalize

CONSONANTS = frozenset("hklmnpw" + OKINA)
# t and s appear in Ni'ihau speech and some Mamaka Kaiao loans (tanika); off by default
EXTENDED_CONSONANTS = CONSONANTS | frozenset("ts")
SHORT_VOWELS = frozenset("aeiou")
LONG_VOWELS = frozenset("āēīōū")
VOWELS = SHORT_VOWELS | LONG_VOWELS
ALPHABET = CONSONANTS | VOWELS
LENGTHEN = str.maketrans("aeiou", "āēīōū")

# falling diphthongs (Parker Jones 2018): nine short, six long
DIPHTHONGS = frozenset(
    ["ai", "ae", "ao", "au", "ei", "eu", "iu", "oi", "ou"] + ["āi", "āe", "āo", "āu", "ēi", "ōu"]
)

WORD_SEPARATORS = frozenset(" -")


def _tokens(text: str) -> list[str]:
    word = normalize(text, lower=True)
    for sep in WORD_SEPARATORS:
        word = word.replace(sep, " ")
    return [t for t in word.split(" ") if t]


def _clean_separators(text: str) -> bool:
    # Strict mode rejects leading, trailing, or doubled separators
    s = normalize(text, lower=True)
    if not s or s[0] in WORD_SEPARATORS or s[-1] in WORD_SEPARATORS:
        return False
    return not any(
        a in WORD_SEPARATORS and b in WORD_SEPARATORS for a, b in zip(s, s[1:], strict=False)
    )


def is_valid_hawaiian(text: str, allow_niihau: bool = False, strict: bool = False) -> bool:
    """True if every word uses Hawaiian letters, ends in a vowel and has no consonant clusters.

    allow_niihau adds t and s. strict also rejects leading, trailing or doubled spaces and
    hyphens.
    """
    tokens = _tokens(text)
    if not tokens or (strict and not _clean_separators(text)):
        return False
    consonants = EXTENDED_CONSONANTS if allow_niihau else CONSONANTS
    return all(_is_valid_word(t, consonants) for t in tokens)


def _is_valid_word(word: str, consonants: frozenset[str] = CONSONANTS) -> bool:
    if any(ch not in consonants | VOWELS for ch in word):
        return False
    if word[-1] in consonants:
        return False
    for a, b in zip(word, word[1:], strict=False):
        if a in consonants and b in consonants:
            return False
    return True


def syllabify(text: str, allow_niihau: bool = False) -> list[str]:
    """Split text into syllables. Spaces and hyphens start a new word."""
    consonants = EXTENDED_CONSONANTS if allow_niihau else CONSONANTS
    out: list[str] = []
    for token in _tokens(text):
        if not _is_valid_word(token, consonants):
            raise ValueError(f"not a valid Hawaiian word: {token}")
        out.extend(_syllabify_word(token, consonants))
    return out


def _syllabify_word(word: str, consonants: frozenset[str]) -> list[str]:
    # greedy on spelling: a listed diphthong is always merged, even across a morpheme seam
    # (ho-'ou-lu for ho'o+ulu); resolving that needs morphology or lexicon IPA
    syllables: list[str] = []
    i = 0
    while i < len(word):
        onset = ""
        if word[i] in consonants:
            onset = word[i]
            i += 1
        nucleus = word[i]
        i += 1
        if i < len(word) and word[i] in VOWELS and (nucleus + word[i]) in DIPHTHONGS:
            nucleus += word[i]
            i += 1
        syllables.append(onset + nucleus)
    return syllables


def mora_count(text: str, allow_niihau: bool = False) -> int:
    """Count moras: long vowels and diphthongs are two, short vowels one."""
    total = 0
    for syl in syllabify(text, allow_niihau):
        nucleus = syl[1:] if syl[0] not in VOWELS else syl
        total += 2 if (len(nucleus) == 2 or nucleus in LONG_VOWELS) else 1
    return total


def lengthen(vowel: str) -> str:
    return vowel.translate(LENGTHEN)
