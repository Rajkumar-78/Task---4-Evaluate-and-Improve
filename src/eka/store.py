"""SQLite-backed chunk + vector store with a file manifest (hash per file) for incremental indexing."""
from __future__ import annotations
import json, sqlite3, time
from pathlib import Path
import numpy as np

SCHEMA = """
CREATE TABLE IF NOT EXISTS files (path TEXT PRIMARY KEY, sha256 TEXT NOT NULL, n_chunks INTEGER NOT NULL,
                                  size INTEGER, indexed_at REAL);
CREATE TABLE IF NOT EXISTS chunks (id TEXT PRIMARY KEY, doc_id TEXT, path TEXT NOT NULL, chunk_index INTEGER,
                                   file_type TEXT, title TEXT, page INTEGER, loc TEXT, heading TEXT, text TEXT,
                                   file_hash TEXT, meta TEXT, vector BLOB);
CREATE INDEX IF NOT EXISTS idx_chunks_path ON chunks(path);
CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value TEXT);
"""


class Store:
    def __init__(self, db_path: Path):
        db_path = Path(db_path); db_path.parent.mkdir(parents=True, exist_ok=True)
        self.path = db_path
        self.db = sqlite3.connect(str(db_path))
        self.db.executescript(SCHEMA)
        self._matrix = None

    # ---- meta
    def get_meta(self, key, default=None):
        r = self.db.execute("SELECT value FROM meta WHERE key=?", (key,)).fetchone()
        return r[0] if r else default

    def set_meta(self, key, value):
        self.db.execute("INSERT INTO meta(key,value) VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value", (key, str(value)))

    # ---- manifest
    def manifest(self) -> dict[str, str]:
        return dict(self.db.execute("SELECT path, sha256 FROM files").fetchall())

    def delete_file(self, path: str):
        self.db.execute("DELETE FROM chunks WHERE path=?", (path,))
        self.db.execute("DELETE FROM files WHERE path=?", (path,))
        self._matrix = None

    def add_file(self, path: str, sha: str, size: int, chunks, vectors: np.ndarray):
        """Atomically replace one file's chunks."""
        with self.db:
            self.db.execute("DELETE FROM chunks WHERE path=?", (path,))
            self.db.executemany(
                "INSERT INTO chunks VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
                [(c.id, c.doc_id, c.file, c.chunk_index, c.file_type, c.title, c.page, c.loc, c.heading, c.text,
                  c.file_hash, json.dumps(c.meta), vectors[i].astype(np.float32).tobytes()) for i, c in enumerate(chunks)])
            self.db.execute("INSERT INTO files VALUES (?,?,?,?,?) ON CONFLICT(path) DO UPDATE SET sha256=excluded.sha256,"
                            "n_chunks=excluded.n_chunks,size=excluded.size,indexed_at=excluded.indexed_at",
                            (path, sha, len(chunks), size, time.time()))
        self._matrix = None

    def reset(self):
        with self.db:
            for t in ("chunks", "files", "meta"):
                self.db.execute(f"DELETE FROM {t}")
        self._matrix = None

    def commit(self): self.db.commit()

    # ---- reads
    def count_chunks(self) -> int: return self.db.execute("SELECT COUNT(*) FROM chunks").fetchone()[0]
    def count_files(self) -> int: return self.db.execute("SELECT COUNT(*) FROM files").fetchone()[0]

    def load_all(self):
        """Return (list[dict], matrix) ordered by rowid. Cached until the next write."""
        if self._matrix is None:
            rows = self.db.execute("SELECT id,doc_id,path,chunk_index,file_type,title,page,loc,heading,text,file_hash,meta,vector "
                                   "FROM chunks ORDER BY path, chunk_index").fetchall()
            self._rows = [dict(id=r[0], doc_id=r[1], file=r[2], chunk_index=r[3], file_type=r[4], title=r[5], page=r[6],
                               loc=r[7], heading=r[8], text=r[9], file_hash=r[10], meta=json.loads(r[11] or "{}")) for r in rows]
            self._matrix = (np.vstack([np.frombuffer(r[12], dtype=np.float32) for r in rows])
                            if rows else np.zeros((0, 1), dtype=np.float32))
        return self._rows, self._matrix

    def close(self): self.db.close()
