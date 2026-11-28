import csv
import hashlib
import json
import math
from collections import Counter

from lookup import Matcher
from recipes import rank_of, read_json, root
from rule import check

data = root / 'data'
reviews = root / 'reviews'
results = root / 'results'
lookups = ('exact', 'similar', 'strict')


def write_csv(name, header, rows):
    with (results / name).open('w', encoding='utf-8', newline='') as handle:
        writer = csv.writer(handle, lineterminator='\n')
        writer.writerow(header)
        writer.writerows(rows)
    print(f'{name}: {len(rows)} rows')


def three_ways(matcher, english):
    """Run the exact lookup, the similar lookup, and the similar lookup with the strict rule."""
    exact, exact_pool = matcher.exact(english)
    similar, similar_pool = matcher.similar(english)
    strict, strict_pool = similar, similar_pool
    rule, missing, added = 'exact', [], []
    if not exact['matched']:
        rule = 'no match'
    if similar.get('used'):
        kept, missing, added = check(english, similar['recipe'])
        rule = 'kept' if kept else 'rejected'
        if not kept:
            strict, strict_pool = dict(top=[], count=0, problem='rejected by rule'), []
    made = dict(
        exact=(exact, exact_pool), similar=(similar, similar_pool), strict=(strict, strict_pool)
    )
    return made, rule, missing, added


def outcome(result, pool, reference):
    """Where the reference ended up for one lookup, plus its rank if in the top ten."""
    if result['problem']:
        return result['problem'], None
    rank = rank_of(reference, [item['hawaiian'] for item in result['top']])
    if rank:
        return 'reference in top ten', rank
    if rank_of(reference, pool):
        return 'reference below top ten', None
    return 'reference not built', None


def evaluation(matcher):
    """Score the 226 evaluation entries.

    Writes evaluation_entries.csv, coverage.csv and predictions.json.
    """
    inputs = read_json(data / 'test_inputs.json')
    references = {row['entryId']: row['hawaiian'] for row in read_json(data / 'test_labels.json')}
    counts = {name: Counter() for name in lookups}
    rows, saved = [], []
    for entry in inputs:
        reference = references[entry['entryId']]
        made, rule, missing, added = three_ways(matcher, entry['english'])
        recipe = made['similar'][0]['recipe'] or ''
        row = [entry['entryId'], entry['english'], reference, recipe, rule]
        row += [' '.join(missing), ' '.join(added)]
        keep = dict(entryId=entry['entryId'], english=entry['english'], reference=reference)
        for name in lookups:
            result, pool = made[name]
            status, rank = outcome(result, pool, reference)
            top = result['top'][0]['hawaiian'] if result['top'] else ''
            row += [result['count'], top, rank or '', status]
            keep[name] = result['top']
            tally = counts[name]
            tally['withCandidates'] += bool(result['top'])
            tally['top1'] += bool(rank and rank <= 1)
            tally['top5'] += bool(rank and rank <= 5)
            tally['top10'] += bool(rank)
            tally['inPool'] += bool(rank_of(reference, pool))
            tally[result['problem']] += 1
        rows.append(row)
        saved.append(keep)
    header = ['entryId', 'english', 'reference', 'similarRecipe', 'rule', 'wordsMissing']
    header += ['wordsAdded']
    for name in lookups:
        header += [f'{name}Candidates', f'{name}Top', f'{name}ReferenceRank', f'{name}Outcome']
    write_csv('evaluation_entries.csv', header, rows)
    summary = []
    for name in lookups:
        tally = counts[name]
        summary.append(
            [name, len(inputs), tally['withCandidates'], tally['top1'], tally['top5']]
            + [tally['top10'], tally['inPool'], tally['no recipe'], tally['missing parts']]
            + [tally['rejected by rule']]
        )
    header = ['lookup', 'entries', 'withCandidates', 'top1', 'top5', 'top10']
    header += ['referenceAnywhereInPool', 'noRecipe', 'missingHawaiianParts', 'rejectedByRule']
    write_csv('coverage.csv', header, summary)
    text = json.dumps(saved, ensure_ascii=False, indent=1) + '\n'
    (results / 'predictions.json').write_text(text, encoding='utf-8')


def development(matcher):
    """Write the development definitions with no exact recipe, with my labels."""
    labels = {row['entryId']: row for row in read_json(reviews / 'development.json')}
    rows = []
    for entry in read_json(data / 'development_inputs.json'):
        made, rule, missing, added = three_ways(matcher, entry['english'])
        if rule == 'exact':
            continue
        label = labels[entry['entryId']]
        similar = made['similar'][0]
        assert label['recipe'] == similar['recipe']
        row = [entry['entryId'], entry['english'], similar['recipe'] or '', label['label']]
        row += [label['note'], rule, ' '.join(missing), ' '.join(added), similar['count']]
        rows.append(row)
    header = ['entryId', 'english', 'similarRecipe', 'label', 'note', 'rule', 'wordsMissing']
    header += ['wordsAdded', 'candidatesFromSimilarRecipe']
    write_csv('development_review.csv', header, rows)
    print('development labels:', dict(Counter(row[3] for row in rows)))


def hash_order(row):
    return hashlib.sha256(row['entryId'].encode()).hexdigest()


def interval(count, total, z=1.96):
    """95% Wilson interval for a proportion."""
    p = count / total
    d = 1 + z * z / total
    centre = (p + z * z / (2 * total)) / d
    spread = z * math.sqrt(p * (1 - p) / total + z * z / (4 * total * total)) / d
    return centre - spread, centre + spread


def samples(matcher):
    """Count similar-only matches in train and development, then write the training sample
    and the good matches.
    """
    population, proposals = [], {}
    for split in ('train', 'development'):  # never the 226 evaluation entries
        counts, found = Counter(), []
        inputs = read_json(data / f'{split}_inputs.json')
        for entry in inputs:
            result, _ = matcher.exact(entry['english'])
            if result['matched']:
                counts['exact'] += 1
            elif not result['recipe']:
                counts['none'] += 1
            else:
                kept, missing, added = check(entry['english'], result['recipe'])
                counts['rejected'] += not kept
                found.append(dict(entry, recipe=result['recipe'], similarity=result['similarity']))
        proposals[split] = found
        row = [split, len(inputs), counts['exact'], counts['none'], len(found), counts['rejected']]
        population.append(row)
    header = ['split', 'inputs', 'exactRecipe', 'noRecipeFound', 'similarRecipeOnly']
    write_csv('population.csv', header + ['rejectedByRule'], population)

    # hash order gives a fixed sample that does not depend on file order
    ordered = sorted(proposals['train'], key=hash_order)
    sample_a = ordered[:150]
    sample_b = [row for row in ordered if row['similarity'] >= 0.9][:150]
    in_a = {row['entryId'] for row in sample_a}
    in_b = {row['entryId'] for row in sample_b}
    labels = {row['entryId']: row for row in read_json(reviews / 'sample.json')}
    assert set(labels) == in_a | in_b
    rows = []
    for pair in sample_a + [row for row in sample_b if row['entryId'] not in in_a]:
        label = labels[pair['entryId']]
        kept, missing, added = check(pair['english'], pair['recipe'])
        entry_id = pair['entryId']
        name = 'A and B' if entry_id in in_a & in_b else 'A' if entry_id in in_a else 'B'
        row = [name, pair['entryId'], pair['english'], pair['recipe'], round(pair['similarity'], 4)]
        row += [label['label'], label['note'], 'kept' if kept else 'rejected']
        rows.append(row + [' '.join(missing), ' '.join(added)])
    header = ['sample', 'entryId', 'english', 'similarRecipe', 'similarity', 'label', 'note']
    header += ['rule', 'wordsMissing', 'wordsAdded']
    write_csv('retention_sample.csv', header, rows)
    good = [row for row in rows if row[5] == 'equivalent']
    write_csv('good_matches.csv', header, good)
    good_a = sum(labels[entry_id]['label'] == 'equivalent' for entry_id in in_a)
    low, high = interval(good_a, len(in_a))
    print(f'good matches in sample A: {good_a} of {len(in_a)} ({low:.2%} to {high:.2%})')
    print('good matches kept by the rule:', sum(row[7] == 'kept' for row in good), 'of', len(good))


def controls():
    """Run the rule on the made-up control pairs."""
    rows = []
    for pair in read_json(reviews / 'controls.json'):
        kept, _, _ = check(pair['english'], pair['recipe'])
        rule = 'kept' if kept else 'rejected'
        rows.append([pair['english'], pair['recipe'], pair['label'], pair['note'], rule])
    write_csv('controls.csv', ['english', 'recipe', 'label', 'note', 'rule'], rows)


def main():
    results.mkdir(exist_ok=True)
    names = ('recipes.json', 'mechanisms.json', 'lexicon.json')
    matcher = Matcher(*(read_json(data / name) for name in names))
    evaluation(matcher)
    development(matcher)
    samples(matcher)
    controls()


if __name__ == '__main__':
    main()
