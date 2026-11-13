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


def _cleanSeparators(text: str) -> bool:
    # Strict mode rejects leading, trailing, or doubled separators
    s = normalize(text, lower=True)
    if not s or s[0] in WORD_SEPARATORS or s[-1] in WORD_SEPARATORS:
        return False
    return not any(
        a in WORD_SEPARATORS and b in WORD_SEPARATORS for a, b in zip(s, s[1:], strict=False)
    )


def isValidHawaiian(text: str, allowNiihau: bool = False, strict: bool = False) -> bool:
    tokens = _tokens(text)
    if not tokens or (strict and not _cleanSeparators(text)):
        return False
    consonants = EXTENDED_CONSONANTS if allowNiihau else CONSONANTS
    return all(_isValidWord(t, consonants) for t in tokens)


def _isValidWord(word: str, consonants: frozenset[str] = CONSONANTS) -> bool:
    if any(ch not in consonants | VOWELS for ch in word):
        return False
    if word[-1] in consonants:
        return False
    for a, b in zip(word, word[1:], strict=False):
        if a in consonants and b in consonants:
            return False
    return True


def syllabify(text: str, allowNiihau: bool = False) -> list[str]:
    # returns syllables across the whole string; hyphens/spaces reset onset
    consonants = EXTENDED_CONSONANTS if allowNiihau else CONSONANTS
    out: list[str] = []
    for token in _tokens(text):
        if not _isValidWord(token, consonants):
            raise ValueError(f"not a valid Hawaiian word: {token}")
        out.extend(_syllabifyWord(token, consonants))
    return out


def _syllabifyWord(word: str, consonants: frozenset[str]) -> list[str]:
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


def moraCount(text: str, allowNiihau: bool = False) -> int:
    total = 0
    for syl in syllabify(text, allowNiihau):
        nucleus = syl[1:] if syl[0] not in VOWELS else syl
        total += 2 if (len(nucleus) == 2 or nucleus in LONG_VOWELS) else 1
    return total


def lengthen(vowel: str) -> str:
    return vowel.translate(LENGTHEN)
