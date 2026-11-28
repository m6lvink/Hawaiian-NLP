import re
import unicodedata
from collections import Counter

stop_words = set('a an the to of in on at by for with as from'.split())


def content_words(text):
    words = re.findall(r'[^\W_]+', unicodedata.normalize('NFC', text).casefold())
    return [word for word in words if word not in stop_words]


def check(definition, recipe):
    """Keep a similar recipe only if its content words equal the definition's, in order.

    Returns (kept, missing words, added words).
    """
    first, second = content_words(definition), content_words(recipe)
    missing = sorted(Counter(first) - Counter(second))
    added = sorted(Counter(second) - Counter(first))
    return bool(first) and first == second, missing, added
