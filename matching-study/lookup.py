import math
import re
import unicodedata
from collections import Counter

from recipes import build_candidates, english_options


# single words and neighbouring word pairs
def features(text):
    words = re.findall(r'[^\W\d_]+', unicodedata.normalize('NFC', text).casefold())
    pairs = {'b:' + a + ' ' + b for a, b in zip(words, words[1:], strict=False)}
    return {'w:' + word for word in words} | pairs


class RecipeIndex:
    """TF-IDF index over the recipe names, used to find the closest one to a definition."""

    def __init__(self, names):
        documents = {name: features(name) for name in sorted(names)}
        counts = Counter(feature for document in documents.values() for feature in document)
        total = len(documents)
        self.idf = {term: math.log((1 + total) / (1 + count)) + 1 for term, count in counts.items()}
        self.vectors = {name: self.vector(name) for name in documents}

    def vector(self, text):
        values = {term: self.idf[term] for term in sorted(features(text)) if term in self.idf}
        length = math.sqrt(sum(value * value for value in values.values()))
        return {term: value / length for term, value in values.items()} if length else {}

    def search(self, english):
        """Recipe names ranked by cosine similarity to the definition."""
        queries = [self.vector(option) for option in english_options(english)]
        ranked = []
        for name, vector in self.vectors.items():
            scores = (
                sum(value * vector.get(term, 0) for term, value in query.items())
                for query in queries
            )
            score = max(scores, default=0)
            if score > 0:
                ranked.append((min(1.0, score), name))
        return sorted(ranked, key=lambda row: (-row[0], row[1]))


class Matcher:
    """Runs the exact and similar lookups over the saved recipes."""

    def __init__(self, recipes, mechanisms, lexicon):
        self.recipes = recipes
        self.mechanisms = mechanisms
        self.lexicon = lexicon
        self.index = RecipeIndex(recipes)

    def exact(self, english):
        """Candidates from exact recipe matches.

        When there is no exact match it still notes the closest recipe name and its similarity.
        """
        result, pool = build_candidates(english, self.recipes, self.mechanisms, self.lexicon)
        result.update(recipe=None, similarity=0.0)
        if not result['matched']:
            found = self.index.search(english)
            if found:
                result.update(similarity=found[0][0], recipe=found[0][1])
        return result, pool

    def similar(self, english):
        """Same as exact(), but builds from the closest recipe name when there is no exact one."""
        result, pool = self.exact(english)
        if result['matched'] or not result['recipe']:
            return result, pool
        name = result['recipe']
        made, pool = build_candidates(
            name, {name: self.recipes[name]}, self.mechanisms, self.lexicon
        )
        for candidate in made['top']:
            candidate['score'] *= result['similarity']
        result.update(top=made['top'], count=made['count'], problem=made['problem'], used=True)
        return result, pool
