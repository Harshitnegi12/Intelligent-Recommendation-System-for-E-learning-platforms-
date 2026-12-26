"""The two machine learning models this app uses, written in plain Python with no compiled packages.

Tfidf turns text into weighted word (or letter-group) vectors, so similar texts get a high cosine score.
SoftmaxRegression is multi-class logistic regression, trained with gradient descent.
Plain Python also means it runs on computers where Windows blocks unsigned compiled files.
"""
import math
import random
import re
from collections import Counter

WORD = re.compile(r"\b\w\w+\b")
STOP = set("""a about above after again all also am an and any are as at be because been before being below between both but by can
could did do does down during each etc few for from further had has have he her here him his how i if in into is it its last less
many me more most much my name next no nor not now of off on once one only or other our out over own part per please same see she
should show side since so some still such system than that the their them then there these they this those three through to too
top two under until up us very via was we well were what when where which while who whole why will with within without would yet
you your""".split())


class Tfidf:
    """Sparse TF-IDF vectors (dicts) of unit length, so a dot product is the cosine similarity."""

    def __init__(self, letters=None, ngrams=(1, 2)):
        self.letters, self.ngrams, self.idf = letters, ngrams, {}

    def _terms(self, text):
        text = text.lower()
        if self.letters:         # groups of letters inside each word: forgiving with Hinglish spelling
            low, high = self.letters
            return [w[i:i + n] for w in (f" {x} " for x in text.split()) for n in range(low, high + 1) for i in range(len(w) - n + 1)]
        words = [w for w in WORD.findall(text) if w not in STOP]
        return [" ".join(words[i:i + n]) for n in range(self.ngrams[0], self.ngrams[1] + 1) for i in range(len(words) - n + 1)]

    def fit(self, texts):
        docs = [set(self._terms(t)) for t in texts]
        seen = Counter(term for d in docs for term in d)
        self.idf = {term: math.log((1 + len(docs)) / (1 + n)) + 1 for term, n in seen.items()}
        return self

    def transform(self, text):
        v = {t: (1 + math.log(n)) * self.idf[t] for t, n in Counter(self._terms(text)).items() if t in self.idf}
        size = math.sqrt(sum(x * x for x in v.values())) or 1.0
        return {t: x / size for t, x in v.items()}


def dot(a, b):
    if len(a) > len(b):
        a, b = b, a
    return sum(x * b[t] for t, x in a.items() if t in b)


def sigmoid(z):
    return 1 / (1 + math.exp(-z)) if z > -700 else 0.0


def softmax(scores):
    top = max(scores)
    e = [math.exp(s - top) for s in scores]
    total = sum(e)
    return [x / total for x in e]


class SoftmaxRegression:
    """Rare classes count as much as common ones. `shrink` keeps weights small, so it does not memorise the examples."""

    def __init__(self, epochs=20, rate=1.0, shrink=0.0006, seed=1):
        self.epochs, self.rate, self.shrink, self.seed = epochs, rate, shrink, seed

    def fit(self, vectors, labels):
        self.classes = sorted(set(labels))
        k, count = len(self.classes), Counter(labels)
        target = [self.classes.index(y) for y in labels]
        weight = [len(labels) / (k * count[y]) for y in labels]
        self.w, self.b = {}, [0.0] * k
        for v in vectors:
            for t in v:
                self.w.setdefault(t, [0.0] * k)
        order, rng = list(range(len(vectors))), random.Random(self.seed)
        for epoch in range(self.epochs):
            rng.shuffle(order)
            step = self.rate / (1 + 0.1 * epoch)
            for i in order:
                error = self.scores(vectors[i])
                error[target[i]] -= 1
                error = [step * weight[i] * e for e in error]
                for t, x in vectors[i].items():
                    self.w[t] = [w - e * x for w, e in zip(self.w[t], error)]
                self.b = [b - 0.1 * e for b, e in zip(self.b, error)]
            keep = max(0.0, 1 - step * self.shrink * len(order))
            for t, row in self.w.items():
                self.w[t] = [w * keep for w in row]
        return self

    def scores(self, v):
        """Probability of each class, in the order of self.classes."""
        s = list(self.b)
        for t, x in v.items():
            row = self.w.get(t)
            if row:
                s = [a + x * w for a, w in zip(s, row)]
        return softmax(s)
