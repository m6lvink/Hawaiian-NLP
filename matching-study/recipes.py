import itertools
import json
import math
import re
import unicodedata
from pathlib import Path

root = Path(__file__).resolve().parent


def readJson(path):
    return json.loads(Path(path).read_text(encoding='utf-8'))


def clean(text):
    return re.sub(r'\s+', ' ', unicodedata.normalize('NFC', text)).strip()


def normalize(text):
    return ' '.join(unicodedata.normalize('NFC', text).casefold().split())


# split a dictionary definition into the separate things it could mean
def englishOptions(text):
    text = re.sub(r'\([^)]*\)', '', text)
    text = re.sub(r'\b(?:i\.e\.|e\.g\.|cf\.)', '', text, flags=re.I)
    text = re.sub(
        r'\b(?:n|nvi|nvt|vt|vi|vs|adj|adv|v|interj|pron|conj|prep)\.', '', text, flags=re.I
    )
    text = re.sub(r'\b(?:kikino|hamani|hehele|ʻaʻano|aʻano|iʻoa)\s*,?', '', text, flags=re.I)
    options = []
    for part in re.split(r'[;,.\n•]+', text):
        part = clean(part).casefold().strip(' :\u2014\u2013-"\u201c\u201d')
        part = re.sub(r'^(?:\d+[) ]+|(?:a|an|the|to)\s+)', '', part)
        if part and part not in options:
            options.append(part)
    return options


def joinParts(left, right, mechanism):
    method = mechanism['method']
    if method == 'concat':
        return left + right
    if method == 'glue':
        return left + mechanism['middle'] + right
    if method == 'drop_left' and len(left) > 1:
        return left[:-1] + right
    return None


# returns the top ten candidates plus every form that was built
def buildCandidates(english, recipes, mechanisms, lexicon):
    matched = [concept for concept in englishOptions(english) if concept in recipes]
    candidates = {}
    for concept in matched:
        recipe = recipes[concept]
        for leftMeaning, rightMeaning in itertools.product(recipe['left'], recipe['right']):
            support = math.sqrt(recipe['counts'][leftMeaning] * recipe['counts'][rightMeaning])
            pairs = itertools.product(lexicon.get(leftMeaning, []), lexicon.get(rightMeaning, []))
            for left, right in pairs:
                # both orders, since some languages put the head last
                for first, second, firstMeaning, secondMeaning in (
                    (left, right, leftMeaning, rightMeaning),
                    (right, left, rightMeaning, leftMeaning),
                ):
                    for mechanism in mechanisms:
                        form = joinParts(first, second, mechanism)
                        if not form:
                            continue
                        score = support * mechanism['frequency']
                        if form not in candidates or score > candidates[form]['score']:
                            candidates[form] = dict(
                                hawaiian=form,
                                components=[first, second],
                                componentMeanings=[firstMeaning, secondMeaning],
                                concept=concept,
                                method=mechanism['method'],
                                middle=mechanism['middle'],
                                score=score,
                            )
    ranked = sorted(
        candidates.values(),
        key=lambda item: (-item['score'], item['hawaiian'], item['concept'], item['components']),
    )
    if ranked:
        problem = None
    elif matched:
        problem = 'missing parts'
    else:
        problem = 'no recipe'
    result = dict(top=ranked[:10], count=len(candidates), matched=matched, problem=problem)
    return result, sorted(candidates)


def rankOf(reference, forms):
    target = normalize(reference)
    for position, form in enumerate(forms, 1):
        if normalize(form) == target:
            return position
    return None
