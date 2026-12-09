"""Incremental ingestion: hash every file, (re)index only new/changed files, drop deleted ones."""
from __future__ import annotations
import logging, time
from dataclasses import dataclass, field
from pathlib import Path

from .chunking import file_sha256, make_chunks
from .config import Config
from .embeddings import get_embedder
from .loaders import LoadError, load_file
from .store import Store

log = logging.getLogger("eka.ingest")


@dataclass
class IngestSummary:
    run_no: int = 0
    files: int = 0
    chunks: int = 0
    new: int = 0
    changed: int = 0
    unchanged: int = 0
    removed: int = 0
    skipped: list = field(default_factory=list)      # [(path, reason)]
    seconds: float = 0.0
    by_type: dict = field(default_factory=dict)

    @property
    def reindexed(self) -> int: return self.new + self.changed

    def headline(self) -> str:
        if self.run_no > 1 and self.reindexed == 0:
            return f"{self.files} files | {self.chunks} chunks | run {self.run_no}: {self.unchanged} unchanged, 0 re-indexed"
        return (f"{self.files} files | {self.chunks} chunks | run {self.run_no}: {self.new} new, {self.changed} changed, "
                f"{self.unchanged} unchanged")

    def report(self) -> str:
        lines = ["=" * 78, "INGESTION SUMMARY", "=" * 78, self.headline(),
                 f"  by type   : " + ", ".join(f"{k}={v}" for k, v in sorted(self.by_type.items())),
                 f"  re-indexed: {self.reindexed} (new={self.new}, changed={self.changed})  removed: {self.removed}",
                 f"  skipped   : {len(self.skipped)}" + ("" if not self.skipped else "  -> " + "; ".join(f"{p} ({r})" for p, r in self.skipped)),
                 f"  time      : {self.seconds:.2f}s", "=" * 78]
        return "\n".join(lines)


def discover(cfg: Config) -> tuple[list[Path], list[tuple[str, str]]]:
    root = cfg.path(cfg.ingest.corpus_dir)
    found, skipped = [], []
    for p in sorted(root.rglob("*")):
        if p.is_dir() or p.name.startswith("."):
            continue
        if p.suffix.lower() in cfg.ingest.supported_ext:
            found.append(p)
        else:
            skipped.append((p.relative_to(root).as_posix(), "unsupported extension"))
    return found, skipped


def ingest(cfg: Config, reset: bool = False, store: Store | None = None) -> IngestSummary:
    t0 = time.perf_counter()
    root = cfg.path(cfg.ingest.corpus_dir)
    own_store = store is None
    store = store or Store(cfg.path(cfg.ingest.db_path))
    embedder = get_embedder(cfg.embedding)
    if reset:
        store.reset()
    # Vectors from a different embedder are incompatible -> force full re-index.
    if store.get_meta("embedder") not in (None, embedder.name):
        log.warning("embedder changed (%s -> %s): re-indexing everything", store.get_meta("embedder"), embedder.name)
        store.reset()
    store.set_meta("embedder", embedder.name)

    s = IngestSummary(run_no=int(store.get_meta("runs", 0)) + 1)
    files, s.skipped = discover(cfg)
    manifest = store.manifest()
    seen = set()

    for p in files:
        rel = p.relative_to(root).as_posix()
        sha = file_sha256(p)
        if manifest.get(rel) == sha:
            s.unchanged += 1; seen.add(rel); continue
        try:
            units, title = load_file(p, cfg.ingest.humanize_values)
            if not units:
                raise LoadError("no extractable text")
        except LoadError as e:
            s.skipped.append((rel, str(e)))
            if rel in manifest: store.delete_file(rel)
            continue
        chunks = make_chunks(rel, p.suffix.lower().lstrip("."), title, units, sha, cfg.ingest.chunk_words,
                             cfg.ingest.chunk_overlap, cfg.ingest.csv_rows_per_chunk)
        vecs = embedder.encode([c.embed_text for c in chunks])
        store.add_file(rel, sha, p.stat().st_size, chunks, vecs)
        if rel in manifest: s.changed += 1
        else: s.new += 1
        seen.add(rel)

    for gone in set(manifest) - seen:                 # deleted from corpus
        store.delete_file(gone); s.removed += 1

    store.set_meta("runs", s.run_no); store.commit()
    s.files, s.chunks = store.count_files(), store.count_chunks()
    for (ft, n) in store.db.execute("SELECT file_type, COUNT(*) FROM files f JOIN (SELECT DISTINCT path, file_type FROM chunks) c "
                                    "ON f.path=c.path GROUP BY file_type"):
        s.by_type[ft] = n
    s.seconds = time.perf_counter() - t0
    if own_store: store.close()
    return s
