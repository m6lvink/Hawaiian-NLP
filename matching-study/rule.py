import re
import unicodedata
from collections import Counter

stopWords = set('a an the to of in on at by for with as from'.split())


def contentWords(text):
    words = re.findall(r'[^\W_]+', unicodedata.normalize('NFC', text).casefold())
    return [word for word in words if word not in stopWords]


# keep a similar recipe only if its content words equal the definition's, in order
def check(definition, recipe):
    first, second = contentWords(definition), contentWords(recipe)
    missing = sorted(Counter(first) - Counter(second))
    added = sorted(Counter(second) - Counter(first))
    return bool(first) and first == second, missing, added
