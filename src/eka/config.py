"""Typed, validated configuration.

Load order (later wins):  defaults  ->  config.yaml  ->  env vars (EKA_<SECTION>__<KEY>)  ->  overrides dict.
Every retrieval component is switchable: use_vector / use_bm25 / use_reranker / use_query_rewrite / top_k.
"""
from __future__ import annotations
import copy, os
from dataclasses import dataclass, field, fields, asdict, is_dataclass
from pathlib import Path
from typing import Any

import yaml

ROOT = Path(__file__).resolve().parents[2]


class ConfigError(ValueError):
    """Raised when a configuration value is invalid."""


@dataclass
class IngestConfig:
    corpus_dir: str = "data/corpus"
    db_path: str = "data/index/kb.sqlite"
    chunk_words: int = 160          # max words per chunk (PDF / DOCX)
    chunk_overlap: int = 30         # words repeated between consecutive chunks of one long page
    csv_rows_per_chunk: int = 1     # 1 row = 1 chunk (precise citations)
    humanize_values: bool = True    # CSV: 4200 in a *_usd column -> $4,200 (matches how people ask)
    supported_ext: tuple = (".pdf", ".docx", ".csv")


@dataclass
class EmbeddingConfig:
    backend: str = "auto"           # auto | sentence-transformers | hashing
    model: str = "sentence-transformers/all-MiniLM-L6-v2"
    hashing_dim: int = 1024


@dataclass
class RetrievalConfig:
    use_vector: bool = True
    use_bm25: bool = True
    use_reranker: bool = True
    use_query_rewrite: bool = False   # bonus
    top_k: int = 5                    # final number of chunks returned
    candidate_k: int = 50             # candidates fed to the reranker
    rrf_k: int = 60                   # RRF constant
    vector_weight: float = 1.0
    bm25_weight: float = 1.0
    reranker_backend: str = "auto"    # auto | cross-encoder | lexical
    reranker_model: str = "cross-encoder/ms-marco-MiniLM-L-6-v2"


@dataclass
class GenerationConfig:
    backend: str = "auto"             # auto | anthropic | extractive
    model: str = "claude-sonnet-5-5"
    max_tokens: int = 600
    timeout_s: float = 30.0
    max_context_chunks: int = 3
    fallback_message: str = "I could not find this in the company documents."
    min_confidence: float = 0.15      # below this -> fallback answer
    min_query_coverage: float = 0.0   # 0 = off. idf-weighted share of question terms that must appear in the context


@dataclass
class APIConfig:
    api_key_env: str = "EKA_API_KEY"
    max_question_chars: int = 1000


@dataclass
class Config:
    ingest: IngestConfig = field(default_factory=IngestConfig)
    embedding: EmbeddingConfig = field(default_factory=EmbeddingConfig)
    retrieval: RetrievalConfig = field(default_factory=RetrievalConfig)
    generation: GenerationConfig = field(default_factory=GenerationConfig)
    api: APIConfig = field(default_factory=APIConfig)

    # ------------------------------------------------------------------ io
    @classmethod
    def load(cls, path: str | Path | None = "config.yaml", overrides: dict | None = None, env: bool = True) -> "Config":
        data: dict[str, Any] = {}
        p = Path(path) if path else None
        if p is not None:
            p = p if p.is_absolute() else ROOT / p
            if p.exists():
                data = yaml.safe_load(p.read_text(encoding="utf-8")) or {}
        if env:
            _apply_env(data)
        if overrides:
            _deep_update(data, overrides)
        return cls.from_dict(data)

    @classmethod
    def from_dict(cls, data: dict) -> "Config":
        cfg = cls()
        for sec_name, values in (data or {}).items():
            if not hasattr(cfg, sec_name):
                raise ConfigError(f"unknown config section '{sec_name}'")
            if not isinstance(values, dict):
                raise ConfigError(f"section '{sec_name}' must be a mapping")
            section = getattr(cfg, sec_name)
            known = {f.name: f for f in fields(section)}
            for k, v in values.items():
                if k not in known:
                    raise ConfigError(f"unknown key '{sec_name}.{k}'")
                setattr(section, k, _coerce(known[k].type, v, f"{sec_name}.{k}"))
        cfg.validate()
        return cfg

    def with_overrides(self, **sections: dict) -> "Config":
        """Return a validated copy, e.g. cfg.with_overrides(retrieval={'use_bm25': False})."""
        d = self.to_dict(); _deep_update(d, sections)
        return Config.from_dict(d)

    def to_dict(self) -> dict:
        return copy.deepcopy(asdict(self))

    # ---------------------------------------------------------- validation
    def validate(self) -> None:
        r, i, g, e = self.retrieval, self.ingest, self.generation, self.embedding
        if not (r.use_vector or r.use_bm25):
            raise ConfigError("at least one of retrieval.use_vector / retrieval.use_bm25 must be true")
        if r.top_k < 1:
            raise ConfigError("retrieval.top_k must be >= 1")
        if r.candidate_k < r.top_k:
            raise ConfigError("retrieval.candidate_k must be >= retrieval.top_k")
        if r.rrf_k < 1:
            raise ConfigError("retrieval.rrf_k must be >= 1")
        if r.vector_weight < 0 or r.bm25_weight < 0:
            raise ConfigError("retrieval weights must be >= 0")
        if r.reranker_backend not in ("auto", "cross-encoder", "lexical"):
            raise ConfigError("retrieval.reranker_backend must be auto | cross-encoder | lexical")
        if e.backend not in ("auto", "sentence-transformers", "hashing"):
            raise ConfigError("embedding.backend must be auto | sentence-transformers | hashing")
        if g.backend not in ("auto", "anthropic", "extractive"):
            raise ConfigError("generation.backend must be auto | anthropic | extractive")
        if i.chunk_words < 20 or not (0 <= i.chunk_overlap < i.chunk_words):
            raise ConfigError("ingest.chunk_words must be >= 20 and 0 <= chunk_overlap < chunk_words")
        if i.csv_rows_per_chunk < 1:
            raise ConfigError("ingest.csv_rows_per_chunk must be >= 1")
        if not 0 <= g.min_query_coverage <= 1:
            raise ConfigError("generation.min_query_coverage must be between 0 and 1")
        if g.timeout_s <= 0:
            raise ConfigError("generation.timeout_s must be > 0")

    # ------------------------------------------------------------- helpers
    def path(self, rel: str) -> Path:
        p = Path(rel)
        return p if p.is_absolute() else ROOT / p


def _deep_update(base: dict, new: dict) -> dict:
    for k, v in new.items():
        if isinstance(v, dict) and isinstance(base.get(k), dict):
            _deep_update(base[k], v)
        else:
            base[k] = v
    return base


def _coerce(tp: Any, value: Any, name: str) -> Any:
    tp = tp if isinstance(tp, str) else getattr(tp, "__name__", str(tp))
    try:
        if tp == "bool":
            if isinstance(value, bool): return value
            if str(value).lower() in ("1", "true", "yes", "on"): return True
            if str(value).lower() in ("0", "false", "no", "off"): return False
            raise ValueError
        if tp == "int":
            if isinstance(value, bool): raise ValueError
            return int(value)
        if tp == "float": return float(value)
        if tp == "str": return str(value)
        if tp.startswith("tuple"): return tuple(value)
    except (TypeError, ValueError):
        raise ConfigError(f"invalid value for {name}: {value!r} (expected {tp})") from None
    return value


def _apply_env(data: dict, prefix: str = "EKA_") -> None:
    for key, val in os.environ.items():
        if not key.startswith(prefix) or "__" not in key:
            continue
        sec, _, name = key[len(prefix):].lower().partition("__")
        if sec in Config.__dataclass_fields__:
            data.setdefault(sec, {})[name] = val
