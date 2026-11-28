import itertools
import json
import math
import re
import unicodedata
from pathlib import Path

root = Path(__file__).resolve().parent


def read_json(path):
    return json.loads(Path(path).read_text(encoding='utf-8'))


def clean(text):
    return re.sub(r'\s+', ' ', unicodedata.normalize('NFC', text)).strip()


def normalize(text):
    return ' '.join(unicodedata.normalize('NFC', text).casefold().split())


def english_options(text):
    """Split a dictionary definition into the separate things it could mean."""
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


def join_parts(left, right, mechanism):
    """Join two Hawaiian parts with one joining rule, or None if the rule can't apply."""
    method = mechanism['method']
    if method == 'concat':
        return left + right
    if method == 'glue':
        return left + mechanism['middle'] + right
    if method == 'drop_left' and len(left) > 1:
        return left[:-1] + right
    return None


def build_candidates(english, recipes, mechanisms, lexicon):
    """Build Hawaiian candidates from every recipe that matches the definition exactly.

    Returns the top ten (with a problem note when nothing was built) plus every form that
    was built.
    """
    matched = [concept for concept in english_options(english) if concept in recipes]
    candidates = {}
    for concept in matched:
        recipe = recipes[concept]
        for left_meaning, right_meaning in itertools.product(recipe['left'], recipe['right']):
            support = math.sqrt(recipe['counts'][left_meaning] * recipe['counts'][right_meaning])
            pairs = itertools.product(lexicon.get(left_meaning, []), lexicon.get(right_meaning, []))
            for left, right in pairs:
                # both orders, since some languages put the head last
                for first, second, first_meaning, second_meaning in (
                    (left, right, left_meaning, right_meaning),
                    (right, left, right_meaning, left_meaning),
                ):
                    for mechanism in mechanisms:
                        form = join_parts(first, second, mechanism)
                        if not form:
                            continue
                        score = support * mechanism['frequency']
                        if form not in candidates or score > candidates[form]['score']:
                            candidates[form] = dict(
                                hawaiian=form,
                                components=[first, second],
                                componentMeanings=[first_meaning, second_meaning],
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


def rank_of(reference, forms):
    """Rank of the reference among the forms, or None if it is not there."""
    target = normalize(reference)
    for position, form in enumerate(forms, 1):
        if normalize(form) == target:
            return position
    return None
