"""Turn units into chunks with stable ids and rich metadata."""
from __future__ import annotations
import hashlib, re
from dataclasses import dataclass, field
from pathlib import Path

from .loaders import Unit


@dataclass
class Chunk:
    id: str                 # stable: <doc_id>-<index>  (doc_id derives from the relative path)
    doc_id: str
    file: str               # relative path inside corpus, posix style
    file_type: str
    title: str
    page: int
    loc: str
    heading: str
    text: str               # text stored for display & BM25
    chunk_index: int
    file_hash: str
    meta: dict = field(default_factory=dict)

    @property
    def embed_text(self) -> str:
        """Text that is embedded: title + heading give the vector context."""
        return f"{self.title}. {self.heading}. {self.text}"


def doc_id_for(rel_path: str) -> str:
    return hashlib.sha1(rel_path.encode("utf-8")).hexdigest()[:10]


def file_sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def split_words(text: str, max_words: int, overlap: int) -> list[str]:
    """Greedy sentence-aware packing with word overlap."""
    words = text.split()
    if len(words) <= max_words:
        return [text]
    sentences = re.split(r"(?<=[.!?])\s+", text)
    out, cur = [], []
    for s in sentences:
        sw = s.split()
        if cur and len(cur) + len(sw) > max_words:
            out.append(" ".join(cur))
            cur = cur[-overlap:] if overlap else []
        cur.extend(sw)
    if cur:
        out.append(" ".join(cur))
    return out


def make_chunks(rel_path: str, file_type: str, title: str, units: list[Unit], file_hash: str,
                chunk_words: int, overlap: int, csv_rows_per_chunk: int = 1) -> list[Chunk]:
    did = doc_id_for(rel_path)
    chunks: list[Chunk] = []

    def add(text, page, loc, heading, meta):
        i = len(chunks)
        chunks.append(Chunk(id=f"{did}-{i:04d}", doc_id=did, file=rel_path, file_type=file_type, title=title,
                            page=page, loc=loc, heading=heading, text=text, chunk_index=i, file_hash=file_hash, meta=meta))

    if file_type == "csv":
        n = csv_rows_per_chunk
        for s in range(0, len(units), n):
            grp = units[s:s + n]
            text = " | ".join(u.text for u in grp)
            loc = grp[0].loc if n == 1 else f"rows {grp[0].page}-{grp[-1].page}"
            add(text, grp[0].page, loc, grp[0].heading, {"source": "csv", "rows": [u.page for u in grp]})
        return chunks

    for u in units:
        for part in split_words(u.text, chunk_words, overlap):
            add(part, u.page, u.loc, u.heading, {"source": file_type})
    return chunks
