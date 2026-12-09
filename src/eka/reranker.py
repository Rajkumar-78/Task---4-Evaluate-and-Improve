"""Rerankers: cross-encoder (production) with a lexical fallback that works offline."""
from __future__ import annotations
import logging, re

from .bm25 import norm_tokens

log = logging.getLogger("eka.reranker")


class CrossEncoderReranker:
    def __init__(self, model: str):
        from sentence_transformers import CrossEncoder  # lazy import
        self._m = CrossEncoder(model)
        self.name = f"cross-encoder:{model}"

    def score(self, query: str, docs: list[str]) -> list[float]:
        return [float(x) for x in self._m.predict([(query, d) for d in docs])]


class LexicalReranker:
    """Offline stand-in for a cross-encoder: scores the *pair* (query, passage) with
    idf-weighted term coverage + bigram/phrase overlap + exact number match + proximity.
    It sees query and passage together (like a cross-encoder) rather than comparing two independent vectors."""
    name = "lexical-pair-scorer"

    def __init__(self, idf: dict[str, float] | None = None):
        self.idf = idf or {}

    def _w(self, t): return self.idf.get(t, 1.0)

    def score(self, query: str, docs: list[str]) -> list[float]:
        q = norm_tokens(query)
        if not q:
            return [0.0] * len(docs)
        qset = set(q)
        qbi = set(zip(q, q[1:]))
        qnums = set(re.findall(r"\d[\d,.]*", query))
        total = sum(self._w(t) for t in qset) or 1.0
        out = []
        for d in docs:
            dt = norm_tokens(d)
            dset = set(dt)
            cov = sum(self._w(t) for t in qset if t in dset) / total
            dbi = set(zip(dt, dt[1:]))
            bi = (len(qbi & dbi) / len(qbi)) if qbi else 0.0
            # proximity: smallest window containing most matched query terms
            pos = [i for i, t in enumerate(dt) if t in qset]
            prox = 0.0
            if len(pos) > 1:
                span = max(1, pos[-1] - pos[0] + 1)
                best = min(len(dt), 40)
                # density of matches inside the best 40-token window
                prox = max(sum(1 for p in pos if s <= p < s + best) for s in pos) / max(1, len(qset))
                prox = min(1.0, prox / 2)
            num = 0.1 if qnums and any(n in d for n in qnums) else 0.0
            out.append(0.55 * cov + 0.25 * bi + 0.15 * prox + num)
        return out


def get_reranker(cfg, idf=None):
    if cfg.reranker_backend in ("auto", "cross-encoder"):
        try:
            return CrossEncoderReranker(cfg.reranker_model)
        except Exception as e:
            if cfg.reranker_backend == "cross-encoder":
                raise
            log.warning("cross-encoder unavailable (%s) -> using lexical reranker fallback", type(e).__name__)
    return LexicalReranker(idf)
