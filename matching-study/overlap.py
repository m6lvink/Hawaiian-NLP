"""Check whether the 226 evaluation entries leak into anything the lookups learn from.

Writes results/overlap.csv with one row per evaluation entry.
"""

from collections import Counter

from recipes import english_options, normalize, read_json, root
from run import write_csv

data = root / 'data'


def labels(split):
    """Entry id --> Hawaiian answer for one split."""
    return {row['entryId']: row['hawaiian'] for row in read_json(data / f'{split}_labels.json')}


def seen_definitions():
    """Training and development definitions --> the entries that use them."""
    seen = {}
    for split in ('train', 'development'):
        answers = labels(split)
        for entry in read_json(data / f'{split}_inputs.json'):
            note = f"{split} {entry['entryId']} {answers[entry['entryId']]}"
            seen.setdefault(normalize(entry['english']), []).append(note)
    return seen


def main():
    recipes = read_json(data / 'recipes.json')
    lexicon = read_json(data / 'lexicon.json')
    definitions = seen_definitions()
    splits = ('train', 'development')
    answers = {normalize(word) for split in splits for word in labels(split).values()}
    lexicon_words = {normalize(word) for words in lexicon.values() for word in words}
    references = labels('test')

    rows, counts = [], Counter()
    for entry in read_json(data / 'test_inputs.json'):
        reference = references[entry['entryId']]
        target = normalize(reference)
        same_definition = definitions.get(normalize(entry['english']), [])
        concepts = [concept for concept in english_options(entry['english']) if concept in recipes]
        # recipes list the languages they came from (haw would mean a possible leak)
        hawaiian_recipe = any('haw' in recipes[concept]['languages'] for concept in concepts)
        flags = dict(
            definition=bool(same_definition),
            answer=target in answers,
            lexicon=target in lexicon_words,
            recipe=bool(concepts),
            hawaiianRecipe=hawaiian_recipe,
        )
        counts.update(name for name, value in flags.items() if value)
        rows.append(
            [entry['entryId'], entry['english'], reference, '; '.join(same_definition)]
            + [flags['answer'], flags['lexicon'], ' | '.join(concepts), hawaiian_recipe]
        )

    header = ['entryId', 'english', 'reference', 'sameDefinitionElsewhere']
    header += ['referenceIsTrainingAnswer', 'referenceInLexicon', 'exactRecipe']
    header += ['recipeUsesHawaiian']
    write_csv('overlap.csv', header, rows)
    languages = {language for recipe in recipes.values() for language in recipe['languages']}
    print(f'recipes: {len(recipes)} from {len(languages)} languages, Hawaiian among them:',
          'haw' in languages)
    print('evaluation entries:', len(rows))
    print('  same definition in training or development:', counts['definition'])
    print('  reference is a training or development answer:', counts['answer'])
    print('  reference stored whole in the lexicon:', counts['lexicon'])
    print('  definition has an exact recipe:', counts['recipe'])
    print('  that recipe uses Hawaiian:', counts['hawaiianRecipe'])


if __name__ == '__main__':
    main()
