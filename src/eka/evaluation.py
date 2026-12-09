"""Evaluation helpers.

Two modes:
  * RAGAS  (`run_ragas.py --mode ragas`)  - faithfulness, answer relevancy, context precision, context recall judged by an LLM.
  * OFFLINE PROXIES (default, no API key)  - deterministic stand-ins with the same names, computed with lexical rules.
    They let the improvement loop run in CI, but they are NOT RAGAS scores and must not be reported as such.
"""
from __future__ import annotations
import json, re
from dataclasses import dataclass, asdict
from pathlib import Path

import numpy as np

from .bm25 import norm_tokens
from .citations import CITE_RE, SENT_SPLIT
from .embeddings import HashingEmbedder

_EMB = HashingEmbedder(1024)


def strip_citations(t: str) -> str:
    return re.sub(r"\s+", " ", CITE_RE.sub("", t)).strip()


def claims(answer: str) -> list[str]:
    return [s for s in SENT_SPLIT.split(strip_citations(answer)) if len(norm_tokens(s)) >= 2]


def faithfulness_proxy(answer: str, contexts: list[str], support: float = 0.8) -> float:
    """Share of answer claims whose content tokens are >= `support` covered by the retrieved contexts."""
    cl = claims(answer)
    if not cl:
        return float("nan")
    ctx = set(norm_tokens(" ".join(contexts)))
    ok = 0
    for c in cl:
        toks = set(norm_tokens(c))
        ok += (len(toks & ctx) / len(toks)) >= support if toks else 0
    return ok / len(cl)


def answer_relevancy_proxy(question: str, answer: str) -> float:
    a = strip_citations(answer)
    if not a:
        return 0.0
    v = _EMB.encode([question, a])
    return float(max(0.0, v[0] @ v[1]))


def _has_fact(text: str, facts: list[str]) -> list[bool]:
    t = text.lower()
    return [f.lower() in t for f in facts]


def context_precision_proxy(contexts: list[str], facts: list[str]) -> float:
    """Average precision where a context is 'relevant' if it contains any key fact (rank aware, like RAGAS context precision)."""
    rel = [any(_has_fact(c, facts)) for c in contexts]
    if not any(rel):
        return 0.0
    hits, s = 0, 0.0
    for i, r in enumerate(rel, 1):
        if r:
            hits += 1; s += hits / i
    return s / hits


def context_recall_proxy(contexts: list[str], facts: list[str]) -> float:
    return sum(_has_fact(" ".join(contexts), facts)) / len(facts) if facts else float("nan")


def fact_hit_rate(answer: str, facts: list[str]) -> float:
    return sum(_has_fact(answer, facts)) / len(facts) if facts else float("nan")


@dataclass
class ItemResult:
    id: str
    question: str
    answer: str
    fallback: bool
    reason: str
    confidence: float
    contexts: list[str]
    sources: list[dict]
    faithfulness: float
    answer_relevancy: float
    context_precision: float
    context_recall: float
    fact_hit_rate: float


def load_golden(path: Path) -> list[dict]:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def run_golden(answerer, golden: list[dict], **overrides) -> list[ItemResult]:
    out = []
    for g in golden:
        a = answerer.ask(g["question"], **overrides)
        if g["answerable"]:
            ctx = a.contexts
            out.append(ItemResult(g["id"], g["question"], a.answer, a.fallback, a.reason, a.confidence, ctx,
                                  [vars(s) for s in a.sources],
                                  float("nan") if a.fallback else faithfulness_proxy(a.answer, ctx),
                                  0.0 if a.fallback else answer_relevancy_proxy(g["question"], a.answer),
                                  context_precision_proxy(ctx, g["key_facts"]), context_recall_proxy(ctx, g["key_facts"]),
                                  0.0 if a.fallback else fact_hit_rate(a.answer, g["key_facts"])))
        else:   # unanswerable: the right behaviour is to abstain
            out.append(ItemResult(g["id"], g["question"], a.answer, a.fallback, a.reason, a.confidence, a.contexts, [],
                                  float("nan"), float("nan"), float("nan"), float("nan"), 1.0 if a.fallback else 0.0))
    return out


def summarise(results: list[ItemResult], golden: list[dict]) -> dict:
    ans = [r for r, g in zip(results, golden) if g["answerable"]]
    una = [r for r, g in zip(results, golden) if not g["answerable"]]
    mean = lambda xs: float(np.nanmean(xs)) if len(xs) and not all(np.isnan(xs)) else float("nan")
    return {
        "faithfulness": mean([r.faithfulness for r in ans]),
        "answer_relevancy": mean([r.answer_relevancy for r in ans]),
        "context_precision": mean([r.context_precision for r in ans]),
        "context_recall": mean([r.context_recall for r in ans]),
        "fact_hit_rate": mean([r.fact_hit_rate for r in ans]),
        "answered_rate": sum(not r.fallback for r in ans) / len(ans),
        "abstention_accuracy": (sum(r.fact_hit_rate for r in una) / len(una)) if una else float("nan"),
        "n_answerable": len(ans), "n_unanswerable": len(una),
    }


def to_json(results: list[ItemResult]) -> list[dict]:
    return [asdict(r) for r in results]
