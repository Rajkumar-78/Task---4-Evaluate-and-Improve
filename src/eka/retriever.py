"""Retrieval pipeline:  [rewrite] -> vector + BM25 -> RRF -> [cross-encoder rerank top-50 -> top-5].

Every stage is switchable through RetrievalConfig (use_vector, use_bm25, use_reranker, use_query_rewrite, top_k).
"""
from __future__ import annotations
import time
from dataclasses import dataclass, field

import numpy as np

from .bm25 import BM25Index
from .config import Config
from .embeddings import get_embedder
from .fusion import reciprocal_rank_fusion
from .query_rewrite import rewrite_query
from .reranker import get_reranker
from .store import Store


@dataclass
class Hit:
    chunk: dict
    score: float
    vector_rank: int | None = None
    bm25_rank: int | None = None
    rerank_score: float | None = None

    @property
    def id(self): return self.chunk["id"]


@dataclass
class RetrievalResult:
    query: str
    effective_query: str
    hits: list[Hit]
    timings_ms: dict = field(default_factory=dict)


class Retriever:
    def __init__(self, cfg: Config, store: Store | None = None, llm_fn=None):
        self.cfg = cfg
        self.store = store or Store(cfg.path(cfg.ingest.db_path))
        self.rows, self.matrix = self.store.load_all()
        if not self.rows:
            raise RuntimeError("index is empty - run `python scripts/ingest.py` first")
        self.embedder = get_embedder(cfg.embedding)
        # BM25 is built over the same text that is displayed, plus title/heading for context.
        self.bm25 = BM25Index([f"{r['title']} {r['heading']} {r['text']}" for r in self.rows])
        self._reranker = None
        self.llm_fn = llm_fn

    @property
    def reranker(self):
        if self._reranker is None:
            self._reranker = get_reranker(self.cfg.retrieval, self.bm25.idf)
        return self._reranker

    # ------------------------------------------------------------------
    def retrieve(self, query: str, **overrides) -> RetrievalResult:
        """overrides lets callers flip switches per call: retrieve(q, use_bm25=False, top_k=3)."""
        rc = self.cfg.with_overrides(retrieval=overrides).retrieval if overrides else self.cfg.retrieval
        t = {}
        t0 = time.perf_counter()
        eq = rewrite_query(query, self.llm_fn) if rc.use_query_rewrite else query
        t["rewrite"] = (time.perf_counter() - t0) * 1000

        rankings, weights, v_rank, b_rank = [], [], {}, {}
        if rc.use_vector:
            t0 = time.perf_counter()
            qv = self.embedder.encode([eq])[0]
            sims = self.matrix @ qv
            order = np.argsort(-sims, kind="stable")[: rc.candidate_k]
            v_rank = {int(i): r for r, i in enumerate(order, 1)}
            rankings.append([int(i) for i in order]); weights.append(rc.vector_weight)
            t["vector"] = (time.perf_counter() - t0) * 1000
        if rc.use_bm25:
            t0 = time.perf_counter()
            ranked = self.bm25.rank(eq, rc.candidate_k)
            b_rank = {i: r for r, (i, _) in enumerate(ranked, 1)}
            rankings.append([i for i, _ in ranked]); weights.append(rc.bm25_weight)
            t["bm25"] = (time.perf_counter() - t0) * 1000

        t0 = time.perf_counter()
        if len(rankings) == 1:
            fused = [(i, 1.0 / (rc.rrf_k + r)) for r, i in enumerate(rankings[0], 1)]
        else:
            fused = reciprocal_rank_fusion(rankings, k=rc.rrf_k, weights=weights)
        t["fusion"] = (time.perf_counter() - t0) * 1000
        cands = fused[: rc.candidate_k]

        hits = [Hit(self.rows[i], s, v_rank.get(i), b_rank.get(i)) for i, s in cands]
        if rc.use_reranker and hits:
            t0 = time.perf_counter()
            scores = self.reranker.score(eq, [f"{h.chunk['title']}. {h.chunk['heading']}. {h.chunk['text']}" for h in hits])
            for h, sc in zip(hits, scores):
                h.rerank_score = sc
            # stable: ties keep fused order
            hits = sorted(hits, key=lambda h: -h.rerank_score)
            for h in hits: h.score = h.rerank_score
            t["rerank"] = (time.perf_counter() - t0) * 1000
        t["total"] = sum(t.values())
        return RetrievalResult(query, eq, hits[: rc.top_k], t)
