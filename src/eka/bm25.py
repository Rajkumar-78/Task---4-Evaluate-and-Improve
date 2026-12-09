"""Small, dependency-free BM25 (Okapi) index over the chunk texts."""
from __future__ import annotations
import math
from collections import Counter

from .embeddings import STOP, tokenize


def norm_tokens(text: str) -> list[str]:
    """Lowercase, drop stop-words, light plural stemming."""
    out = []
    for t in tokenize(text):
        if t in STOP:
            continue
        if len(t) > 3 and t.endswith("s") and not t.endswith("ss"):
            t = t[:-1]
        out.append(t)
    return out


class BM25Index:
    def __init__(self, docs: list[str], k1: float = 1.5, b: float = 0.75):
        self.k1, self.b = k1, b
        self.tf = [Counter(norm_tokens(d)) for d in docs]
        self.len = [sum(c.values()) for c in self.tf]
        self.avg = (sum(self.len) / len(self.len)) if self.len else 0.0
        df = Counter()
        for c in self.tf:
            df.update(c.keys())
        n = len(docs)
        self.idf = {t: math.log(1 + (n - d + 0.5) / (d + 0.5)) for t, d in df.items()}
        self.n = n

    def scores(self, query: str) -> list[float]:
        q = norm_tokens(query)
        s = [0.0] * self.n
        for t in set(q):
            idf = self.idf.get(t)
            if idf is None:
                continue
            for i, c in enumerate(self.tf):
                f = c.get(t)
                if f:
                    s[i] += idf * f * (self.k1 + 1) / (f + self.k1 * (1 - self.b + self.b * self.len[i] / (self.avg or 1)))
        return s

    def rank(self, query: str, k: int) -> list[tuple[int, float]]:
        sc = self.scores(query)
        order = sorted(range(self.n), key=lambda i: (-sc[i], i))[:k]
        return [(i, sc[i]) for i in order if sc[i] > 0]
