"""Give the generator the right parts for each evaluation word and see where the answer ranks.

If the answer ranks well here, the weak spot is finding the recipe, not building the word.
Writes results/oracle.csv with one row per evaluation entry.
"""

from collections import Counter, defaultdict

from recipes import build_candidates, join_parts, normalize, rank_of, read_json, root
from run import write_csv

data = root / 'data'


def splits(target, meanings, mechanisms):
    """Every way to write the answer as two lexicon words joined by one joining rule."""
    found = set()
    for left in meanings:
        for mechanism in mechanisms:
            if mechanism['method'] == 'drop_left':
                right = target[len(left) - 1 :]
            else:
                right = target[len(left) + len(mechanism['middle']) :]
            if right in meanings and normalize(join_parts(left, right, mechanism) or '') == target:
                found.add((left, right))
    return sorted(found)


def rank_with(left_meanings, right_meanings, reference, mechanisms, lexicon):
    """Rank of the reference when the recipe is exactly these meanings (None if not top ten)."""
    counts = {meaning: 1 for meaning in left_meanings + right_meanings}
    recipe = {'oracle': dict(left=left_meanings, right=right_meanings, counts=counts)}
    result, _ = build_candidates('oracle', recipe, mechanisms, lexicon)
    return rank_of(reference, [item['hawaiian'] for item in result['top']]), result['count']


def best(ranks):
    """Lowest rank in the list, or None if none made the top ten."""
    return min((rank for rank in ranks if rank), default=None)


def main():
    lexicon = read_json(data / 'lexicon.json')
    mechanisms = read_json(data / 'mechanisms.json')
    references = {row['entryId']: row['hawaiian'] for row in read_json(data / 'test_labels.json')}
    meanings = defaultdict(set)
    for meaning, words in lexicon.items():
        for word in words:
            meanings[normalize(word)].add(meaning)

    rows, counts = [], Counter()
    for entry in read_json(data / 'test_inputs.json'):
        reference = references[entry['entryId']]
        options = splits(normalize(reference), meanings, mechanisms)
        all_ranks, sense_ranks, parts = [], [], []
        for left, right in options:
            lefts, rights = sorted(meanings[left]), sorted(meanings[right])
            parts.append(f'{left} + {right}')
            # all senses of both parts at once (the recipe knows the words, not the sense)
            all_ranks.append(rank_with(lefts, rights, reference, mechanisms, lexicon)[0])
            # one sense per part, best pair kept (upper bound)
            for left_meaning in lefts:
                for right_meaning in rights:
                    pair = [left_meaning], [right_meaning]
                    rank, _ = rank_with(*pair, reference, mechanisms, lexicon)
                    sense_ranks.append(rank)
        all_senses, best_sense = best(all_ranks), best(sense_ranks)
        counts['split'] += bool(options)
        counts['all top1'] += all_senses == 1
        counts['all top10'] += bool(all_senses)
        counts['sense top1'] += best_sense == 1
        counts['sense top10'] += bool(best_sense)
        rows.append(
            [entry['entryId'], entry['english'], reference, ' | '.join(parts)]
            + [all_senses or '', best_sense or '']
        )

    header = ['entryId', 'english', 'reference', 'twoPartSplits']
    header += ['rankAllSenses', 'rankBestSense']
    write_csv('oracle.csv', header, rows)
    print('evaluation entries:', len(rows))
    print('  answer can be written as two lexicon words:', counts['split'])
    for name in ('all', 'sense'):
        label = 'all senses' if name == 'all' else 'best sense'
        top1, top10 = counts[f'{name} top1'], counts[f'{name} top10']
        print(f'  given those parts, {label}: top 1 {top1}, top 10 {top10}')


if __name__ == '__main__':
    main()
