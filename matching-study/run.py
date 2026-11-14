import csv
import hashlib
import json
import math
from collections import Counter

from lookup import Matcher
from recipes import rankOf, readJson, root
from rule import check

data = root / 'data'
reviews = root / 'reviews'
results = root / 'results'
lookups = ('exact', 'similar', 'strict')


def writeCsv(name, header, rows):
    with (results / name).open('w', encoding='utf-8', newline='') as handle:
        writer = csv.writer(handle, lineterminator='\n')
        writer.writerow(header)
        writer.writerows(rows)
    print(f'{name}: {len(rows)} rows')


# exact, similar, and similar with the strict rule
def threeWays(matcher, english):
    exact, exactPool = matcher.exact(english)
    similar, similarPool = matcher.similar(english)
    strict, strictPool = similar, similarPool
    rule, missing, added = 'exact', [], []
    if not exact['matched']:
        rule = 'no match'
    if similar.get('used'):
        kept, missing, added = check(english, similar['recipe'])
        rule = 'kept' if kept else 'rejected'
        if not kept:
            strict, strictPool = dict(top=[], count=0, problem='rejected by rule'), []
    made = dict(
        exact=(exact, exactPool), similar=(similar, similarPool), strict=(strict, strictPool)
    )
    return made, rule, missing, added


def outcome(result, pool, reference):
    if result['problem']:
        return result['problem'], None
    rank = rankOf(reference, [item['hawaiian'] for item in result['top']])
    if rank:
        return 'reference in top ten', rank
    if rankOf(reference, pool):
        return 'reference below top ten', None
    return 'reference not built', None


def evaluation(matcher):
    inputs = readJson(data / 'test_inputs.json')
    references = {row['entryId']: row['hawaiian'] for row in readJson(data / 'test_labels.json')}
    counts = {name: Counter() for name in lookups}
    rows, saved = [], []
    for entry in inputs:
        reference = references[entry['entryId']]
        made, rule, missing, added = threeWays(matcher, entry['english'])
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
            tally['inPool'] += bool(rankOf(reference, pool))
            tally[result['problem']] += 1
        rows.append(row)
        saved.append(keep)
    header = ['entryId', 'english', 'reference', 'similarRecipe', 'rule', 'wordsMissing']
    header += ['wordsAdded']
    for name in lookups:
        header += [f'{name}Candidates', f'{name}Top', f'{name}ReferenceRank', f'{name}Outcome']
    writeCsv('evaluation_entries.csv', header, rows)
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
    writeCsv('coverage.csv', header, summary)
    text = json.dumps(saved, ensure_ascii=False, indent=1) + '\n'
    (results / 'predictions.json').write_text(text, encoding='utf-8')


def development(matcher):
    labels = {row['entryId']: row for row in readJson(reviews / 'development.json')}
    rows = []
    for entry in readJson(data / 'development_inputs.json'):
        made, rule, missing, added = threeWays(matcher, entry['english'])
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
    writeCsv('development_review.csv', header, rows)
    print('development labels:', dict(Counter(row[3] for row in rows)))


def hashOrder(row):
    return hashlib.sha256(row['entryId'].encode()).hexdigest()


# 95% interval for a proportion (Wilson)
def interval(count, total, z=1.96):
    p = count / total
    d = 1 + z * z / total
    centre = (p + z * z / (2 * total)) / d
    spread = z * math.sqrt(p * (1 - p) / total + z * z / (4 * total * total)) / d
    return centre - spread, centre + spread


def samples(matcher):
    population, proposals = [], {}
    for split in ('train', 'development'):  # never the 226 evaluation entries
        counts, found = Counter(), []
        inputs = readJson(data / f'{split}_inputs.json')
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
    writeCsv('population.csv', header + ['rejectedByRule'], population)

    # hash order gives a fixed sample that does not depend on file order
    ordered = sorted(proposals['train'], key=hashOrder)
    sampleA = ordered[:150]
    sampleB = [row for row in ordered if row['similarity'] >= 0.9][:150]
    inA = {row['entryId'] for row in sampleA}
    inB = {row['entryId'] for row in sampleB}
    labels = {row['entryId']: row for row in readJson(reviews / 'sample.json')}
    assert set(labels) == inA | inB
    rows = []
    for pair in sampleA + [row for row in sampleB if row['entryId'] not in inA]:
        label = labels[pair['entryId']]
        kept, missing, added = check(pair['english'], pair['recipe'])
        name = 'A and B' if pair['entryId'] in inA & inB else 'A' if pair['entryId'] in inA else 'B'
        row = [name, pair['entryId'], pair['english'], pair['recipe'], round(pair['similarity'], 4)]
        row += [label['label'], label['note'], 'kept' if kept else 'rejected']
        rows.append(row + [' '.join(missing), ' '.join(added)])
    header = ['sample', 'entryId', 'english', 'similarRecipe', 'similarity', 'label', 'note']
    header += ['rule', 'wordsMissing', 'wordsAdded']
    writeCsv('retention_sample.csv', header, rows)
    good = [row for row in rows if row[5] == 'equivalent']
    writeCsv('good_matches.csv', header, good)
    goodA = sum(labels[entryId]['label'] == 'equivalent' for entryId in inA)
    low, high = interval(goodA, len(inA))
    print(f'good matches in sample A: {goodA} of {len(inA)} ({low:.2%} to {high:.2%})')
    print('good matches kept by the rule:', sum(row[7] == 'kept' for row in good), 'of', len(good))


def controls():
    rows = []
    for pair in readJson(reviews / 'controls.json'):
        kept, _, _ = check(pair['english'], pair['recipe'])
        rule = 'kept' if kept else 'rejected'
        rows.append([pair['english'], pair['recipe'], pair['label'], pair['note'], rule])
    writeCsv('controls.csv', ['english', 'recipe', 'label', 'note', 'rule'], rows)


def main():
    results.mkdir(exist_ok=True)
    names = ('recipes.json', 'mechanisms.json', 'lexicon.json')
    matcher = Matcher(*(readJson(data / name) for name in names))
    evaluation(matcher)
    development(matcher)
    samples(matcher)
    controls()


if __name__ == '__main__':
    main()
