"""Answer pipeline: retrieve -> build prompt -> LLM (with timeout) -> validate citations -> response object."""
from __future__ import annotations
import math, time
from concurrent.futures import ThreadPoolExecutor, TimeoutError as FutTimeout
from dataclasses import dataclass, field
from pathlib import PurePosixPath

from . import citations
from .config import Config
from .bm25 import norm_tokens
from .llm import LLMError, LLMTimeout, get_llm
from .retriever import Retriever

SYSTEM_PROMPT = """You are the Northwind Dynamics Enterprise Knowledge Assistant.
Answer ONLY from the CONTEXT blocks. Rules:
1. Every sentence that states a fact must end with the citation of the block it came from, copied exactly as in the
   block header, e.g. [leave_policy.pdf, p.4]. One citation per bracket.
2. Never cite a source that is not in the CONTEXT. Never use outside knowledge.
3. Be concise (1-4 sentences). Keep numbers, units and names exactly as written.
4. If the CONTEXT does not contain the answer, reply with exactly: {fallback}"""

_POOL = ThreadPoolExecutor(max_workers=4, thread_name_prefix="llm")


@dataclass
class Source:
    file: str
    page: int
    location: str
    snippet: str


@dataclass
class Answer:
    answer: str
    sources: list[Source] = field(default_factory=list)
    confidence: float = 0.0
    fallback: bool = False
    reason: str = "ok"                  # ok | no_results | low_retrieval_score | low_query_coverage | no_valid_citation | model_declined
    timings_ms: dict = field(default_factory=dict)
    contexts: list[str] = field(default_factory=list)       # exact texts sent to the LLM (used by evaluation)


def build_prompt(question: str, hits) -> str:
    blocks = "\n\n".join(f"### {citations.cite_label(h.chunk['file'], h.chunk['loc'])}\n{h.chunk['text']}" for h in hits)
    return f"CONTEXT:\n{blocks}\n\nQuestion: {question}"


def retrieval_signal(hits, retriever: Retriever, cfg: Config) -> float:
    """Map the top hit's score to 0..1 independent of the backend."""
    if not hits:
        return 0.0
    top = hits[0]
    if top.rerank_score is not None:
        s = top.rerank_score
        return 1 / (1 + math.exp(-s)) if retriever.reranker.name.startswith("cross-encoder") else max(0.0, min(1.0, s))
    r = cfg.retrieval
    best = ((r.vector_weight if r.use_vector else 0) + (r.bm25_weight if r.use_bm25 else 0)) / (r.rrf_k + 1)
    return max(0.0, min(1.0, top.score / best)) if best else 0.0


def query_coverage(question: str, hits, idf: dict) -> float:
    """idf-weighted share of the question's content terms that occur in the retrieved context.
    Terms unknown to the corpus get the maximum idf (they are the most informative and clearly NOT covered)."""
    terms = set(norm_tokens(question))
    if not terms or not hits:
        return 0.0
    top = max(idf.values()) if idf else 1.0
    ctx = set(norm_tokens(" ".join(f"{h.chunk['title']} {h.chunk['heading']} {h.chunk['text']}" for h in hits)))
    w = {t: idf.get(t, top) for t in terms}
    return sum(w[t] for t in terms if t in ctx) / sum(w.values())


class Answerer:
    def __init__(self, cfg: Config, retriever: Retriever | None = None, llm=None):
        self.cfg = cfg
        self.retriever = retriever or Retriever(cfg)
        self.llm = llm or get_llm(cfg.generation)
        self.system = SYSTEM_PROMPT.format(fallback=cfg.generation.fallback_message)

    def fallback(self, reason, t, conf=0.0, contexts=None) -> Answer:
        return Answer(self.cfg.generation.fallback_message, [], conf, True, reason, t, contexts or [])

    def ask(self, question: str, **retrieval_overrides) -> Answer:
        g = self.cfg.generation
        t0 = time.perf_counter()
        res = self.retriever.retrieve(question, **retrieval_overrides)
        t = dict(res.timings_ms)
        hits = res.hits[: g.max_context_chunks]
        if not hits:
            return self.fallback("no_results", t)
        signal = retrieval_signal(hits, self.retriever, self.cfg)
        if signal < g.min_confidence:                       # nothing relevant -> do not even call the LLM
            return self.fallback("low_retrieval_score", t, 0.0, [h.chunk["text"] for h in hits])

        if g.min_query_coverage > 0 and query_coverage(question, hits, self.retriever.bm25.idf) < g.min_query_coverage:
            return self.fallback("low_query_coverage", t, 0.0, [h.chunk["text"] for h in hits])

        prompt = build_prompt(question, hits)
        t1 = time.perf_counter()
        fut = _POOL.submit(self.llm.generate, self.system, prompt, g.timeout_s)
        try:
            raw = fut.result(timeout=g.timeout_s + 2)       # hard stop even if the client ignores its own timeout
        except FutTimeout as e:
            fut.cancel(); raise LLMTimeout(f"LLM did not answer within {g.timeout_s:.0f}s") from e
        except LLMError:
            raise
        except Exception as e:                              # unexpected client error -> uniform LLMError
            raise LLMError(f"{type(e).__name__}: {e}") from e
        t["llm"] = (time.perf_counter() - t1) * 1000

        contexts = [h.chunk["text"] for h in hits]
        if raw.strip().rstrip(".") == g.fallback_message.rstrip("."):
            return self.fallback("model_declined", t, 0.0, contexts)
        v = citations.validate(raw, hits)
        if not v.ok:                                        # contract: >= 1 valid source or the fallback message
            return self.fallback("no_valid_citation", t, 0.0, contexts)

        by_key = {(PurePosixPath(h.chunk["file"]).name, h.chunk["loc"].lower()): h for h in hits}
        sources = []
        for f, loc in v.valid:
            h = by_key[(f, loc)]
            sn = h.chunk["text"]
            sources.append(Source(h.chunk["file"], h.chunk["page"], h.chunk["loc"], sn if len(sn) <= 220 else sn[:217].rstrip() + "..."))
        penalty = 0.15 * min(len(v.invalid), 2)             # invented citations lower trust
        conf = max(0.0, min(1.0, 0.6 * signal + 0.4 * v.coverage - penalty))
        t["total"] = (time.perf_counter() - t0) * 1000
        return Answer(v.cleaned, sources, round(conf, 2), False, "ok", t, contexts)
