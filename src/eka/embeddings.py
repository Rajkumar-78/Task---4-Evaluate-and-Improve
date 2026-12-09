"""Embedding backends.

* SentenceTransformerEmbedder - production default (all-MiniLM-L6-v2), used if the library + model are available.
* HashingEmbedder            - dependency-free, deterministic, offline fallback (word 1-2 grams + char 3-grams
                               hashed into a fixed-size signed vector). Good enough for demos/tests; swap in a
                               real model for production quality.
"""
from __future__ import annotations
import logging, math, re, zlib
import numpy as np

log = logging.getLogger("eka.embeddings")
_TOKEN = re.compile(r"[a-z0-9$%+.\-]+")
STOP = frozenset("a an the of to in on for and or is are was were be by with at as it its this that from what how when who which do does can i my we our".split())


def tokenize(text: str) -> list[str]:
    return [t.strip(".-") for t in _TOKEN.findall(text.lower()) if t.strip(".-")]


class HashingEmbedder:
    def __init__(self, dim: int = 1024):
        self.dim = dim
        self.name = f"hashing-{dim}"

    def _feats(self, text: str):
        toks = [t for t in tokenize(text) if t not in STOP]
        for t in toks:
            yield t, 1.0
            if len(t) > 4:
                p = f"<{t}>"
                for i in range(len(p) - 2):
                    yield "c:" + p[i:i + 3], 0.35
        for a, b in zip(toks, toks[1:]):
            yield f"{a}_{b}", 0.8

    def encode(self, texts: list[str]) -> np.ndarray:
        out = np.zeros((len(texts), self.dim), dtype=np.float32)
        for r, text in enumerate(texts):
            for f, w in self._feats(text):
                h = zlib.crc32(f.encode())
                out[r, h % self.dim] += w * (1.0 if (h >> 16) & 1 else -1.0)
            n = np.linalg.norm(out[r])
            if n > 0: out[r] /= n
        return out


class SentenceTransformerEmbedder:
    def __init__(self, model: str):
        from sentence_transformers import SentenceTransformer  # lazy import
        self._m = SentenceTransformer(model)
        self.name = f"st:{model}"

    def encode(self, texts: list[str]) -> np.ndarray:
        v = self._m.encode(texts, normalize_embeddings=True, show_progress_bar=False, batch_size=64)
        return np.asarray(v, dtype=np.float32)


_CACHE: dict = {}


def get_embedder(cfg):
    """cfg: EmbeddingConfig. 'auto' tries sentence-transformers and silently falls back to hashing."""
    key = (cfg.backend, cfg.model, cfg.hashing_dim)
    if key in _CACHE:
        return _CACHE[key]
    emb = None
    if cfg.backend in ("auto", "sentence-transformers"):
        try:
            emb = SentenceTransformerEmbedder(cfg.model)
        except Exception as e:
            if cfg.backend == "sentence-transformers":
                raise
            log.warning("sentence-transformers unavailable (%s) -> using offline hashing embedder", type(e).__name__)
    if emb is None:
        emb = HashingEmbedder(cfg.hashing_dim)
    _CACHE[key] = emb
    return emb
