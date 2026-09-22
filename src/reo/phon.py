from reo.ortho import OKINA, normalize

CONSONANTS = frozenset("hklmnpw" + OKINA)
# t and s appear in Niʻihau speech and some Māmaka Kaiao loans (tanika); off by default
EXTENDED_CONSONANTS = CONSONANTS | frozenset("ts")
SHORT_VOWELS = frozenset("aeiou")
LONG_VOWELS = frozenset("āēīōū")
VOWELS = SHORT_VOWELS | LONG_VOWELS
ALPHABET = CONSONANTS | VOWELS

# falling diphthongs (Pukui-Elbert, Parker Jones 2018); first member may be long
DIPHTHONGS = frozenset(
    ["ai", "ae", "ao", "au", "ei", "eu", "iu", "oi", "ou"]
    + ["āi", "āe", "āo", "āu", "ēi", "ēu", "īu", "ōi", "ōu"]
)

WORD_SEPARATORS = frozenset(" -")


def _tokens(text: str) -> list[str]:
    word = normalize(text, lower=True)
    for sep in WORD_SEPARATORS:
        word = word.replace(sep, " ")
    return [t for t in word.split(" ") if t]


def isValidHawaiian(text: str, allowNiihau: bool = False) -> bool:
    tokens = _tokens(text)
    if not tokens:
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


def syllabify(text: str) -> list[str]:
    # returns syllables across the whole string; hyphens/spaces reset onset
    out: list[str] = []
    for token in _tokens(text):
        if not _isValidWord(token):
            raise ValueError(f"not a valid Hawaiian word: {token}")
        out.extend(_syllabifyWord(token))
    return out


def _syllabifyWord(word: str) -> list[str]:
    # greedy: a diphthong is always merged (kau-a), even across a morpheme seam (ho-ʻoi-a)
    syllables: list[str] = []
    i = 0
    while i < len(word):
        onset = ""
        if word[i] in CONSONANTS:
            onset = word[i]
            i += 1
        nucleus = word[i]
        i += 1
        if i < len(word) and word[i] in VOWELS and (nucleus + word[i]) in DIPHTHONGS:
            nucleus += word[i]
            i += 1
        syllables.append(onset + nucleus)
    return syllables


def moraCount(text: str) -> int:
    total = 0
    for syl in syllabify(text):
        nucleus = syl[1:] if syl[0] in CONSONANTS else syl
        total += 2 if (len(nucleus) == 2 or nucleus in LONG_VOWELS) else 1
    return total
