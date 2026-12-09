"""Inline citations: format, extract and validate.

Format:  [leave_policy.pdf, p.4]   |   [faq.csv, row 12]   (file basename + location, exactly as shown in the context headers)
A citation is VALID only if (file, location) was actually part of the retrieved context -> blocks invented sources.
"""
from __future__ import annotations
import re
from dataclasses import dataclass, field
from pathlib import PurePosixPath

CITE_RE = re.compile(r"\[(?P<file>[\w.\-]+\.(?:pdf|docx|csv)),\s*(?P<loc>p\.\d+|rows? \d+(?:-\d+)?)\]", re.I)
SENT_SPLIT = re.compile(r"(?<=[.!?])\s+(?=[A-Z0-9])")


def cite_label(file: str, loc: str) -> str:
    return f"[{PurePosixPath(file).name}, {loc}]"


@dataclass
class Validation:
    ok: bool
    valid: list[tuple[str, str]] = field(default_factory=list)       # unique, order of appearance
    invalid: list[tuple[str, str]] = field(default_factory=list)
    cleaned: str = ""
    coverage: float = 0.0        # share of answer sentences carrying >= 1 valid citation


def extract(text: str) -> list[tuple[str, str]]:
    return [(m.group("file"), m.group("loc").lower()) for m in CITE_RE.finditer(text)]


def validate(answer: str, hits) -> Validation:
    """hits: objects with .chunk['file'] and .chunk['loc'] (retrieved context)."""
    allowed = {(PurePosixPath(h.chunk["file"]).name, h.chunk["loc"].lower()) for h in hits}
    valid, invalid = [], []
    for c in extract(answer):
        bucket = valid if c in allowed else invalid
        if c not in bucket:
            bucket.append(c)

    def keep(m):
        return m.group(0) if (m.group("file"), m.group("loc").lower()) in allowed else ""

    cleaned = re.sub(r"\s+([.,;])", r"\1", re.sub(r"  +", " ", CITE_RE.sub(keep, answer))).strip()
    sents = [s for s in SENT_SPLIT.split(cleaned) if s.strip()]
    cov = (sum(1 for s in sents if CITE_RE.search(s)) / len(sents)) if sents else 0.0
    return Validation(ok=bool(valid), valid=valid, invalid=invalid, cleaned=cleaned, coverage=cov)
