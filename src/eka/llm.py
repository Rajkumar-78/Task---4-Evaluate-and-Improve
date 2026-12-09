"""LLM backends behind one tiny interface:  generate(system, user, timeout) -> str.

* AnthropicLLM   - real Claude via the `anthropic` SDK (needs ANTHROPIC_API_KEY).
* ExtractiveLLM  - offline, deterministic: copies the best-matching sentences from the supplied context and cites them.
                   Used for demos/CI when no API key is set. It is NOT an abstractive model.
Tests inject their own fake with the same interface.
"""
from __future__ import annotations
import os, re

from .bm25 import norm_tokens


class LLMError(Exception):
    """Any LLM failure (network, auth, rate limit, bad response)."""


class LLMTimeout(LLMError):
    """The LLM did not answer in time."""


class AnthropicLLM:
    def __init__(self, model: str, max_tokens: int = 600):
        import anthropic
        self._sdk = anthropic
        self.model, self.max_tokens = model, max_tokens
        self.name = f"anthropic:{model}"

    def generate(self, system: str, user: str, timeout: float) -> str:
        try:
            client = self._sdk.Anthropic(timeout=timeout, max_retries=1)
            msg = client.messages.create(model=self.model, max_tokens=self.max_tokens, temperature=0,
                                         system=system, messages=[{"role": "user", "content": user}])
            return "".join(b.text for b in msg.content if getattr(b, "type", "") == "text").strip()
        except self._sdk.APITimeoutError as e:
            raise LLMTimeout(str(e)) from e
        except self._sdk.APIError as e:
            raise LLMError(f"{type(e).__name__}: {e}") from e


_CTX = re.compile(r"### \[(?P<cite>[^\]]+)\]\n(?P<text>.*?)(?=\n### \[|\n\nQuestion:|\Z)", re.S)


class ExtractiveLLM:
    name = "extractive-offline"

    def __init__(self, fallback: str, max_sentences: int = 2, min_overlap: float = 0.34):
        self.fallback, self.max_sentences, self.min_overlap = fallback, max_sentences, min_overlap

    def generate(self, system: str, user: str, timeout: float) -> str:
        q = user.rsplit("Question:", 1)[-1].strip()
        qt = set(norm_tokens(q))
        if not qt:
            return self.fallback
        cands = []
        for order, m in enumerate(_CTX.finditer(user)):
            for sent in re.split(r"(?<=[.!?])\s+", m.group("text").strip()):
                st = set(norm_tokens(sent))
                if not st:
                    continue
                ov = len(qt & st) / len(qt)
                cands.append((ov, -order, sent.strip(), m.group("cite")))
        cands.sort(reverse=True)
        picked = [c for c in cands if c[0] >= self.min_overlap][: self.max_sentences]
        if not picked:
            return self.fallback
        return " ".join(f"{s.rstrip('.')}. [{cite}]" for _, _, s, cite in picked)


def get_llm(cfg):
    """cfg: GenerationConfig."""
    if cfg.backend in ("auto", "anthropic"):
        if os.environ.get("ANTHROPIC_API_KEY"):
            try:
                return AnthropicLLM(cfg.model, cfg.max_tokens)
            except ImportError:
                if cfg.backend == "anthropic":
                    raise
        elif cfg.backend == "anthropic":
            raise LLMError("generation.backend=anthropic but ANTHROPIC_API_KEY is not set")
    return ExtractiveLLM(cfg.fallback_message)
