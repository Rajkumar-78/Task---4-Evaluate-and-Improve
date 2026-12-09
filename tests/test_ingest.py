import csv
from pathlib import Path

import pytest
from docx import Document

from eka.chunking import doc_id_for, make_chunks, split_words
from eka.config import Config
from eka.ingest import ingest
from eka.loaders import Unit


@pytest.fixture()
def cfg(tmp_path):
    corpus = tmp_path / "corpus"; corpus.mkdir()
    d = Document(); d.add_heading("Guide", 0); d.add_heading("Rules", 1); d.add_paragraph("Staff get 10 days of leave."); d.save(corpus / "a.docx")
    with open(corpus / "b.csv", "w", newline="") as f:
        w = csv.writer(f); w.writerow(["q", "a"]); w.writerow(["x?", "y"]); w.writerow(["z?", "w"])
    (corpus / "notes.txt").write_text("unsupported")
    (corpus / "broken.pdf").write_bytes(b"not a pdf")
    return Config.load(None, overrides={"ingest": {"corpus_dir": str(corpus), "db_path": str(tmp_path / "i.sqlite")},
                                        "embedding": {"backend": "hashing"}}, env=False)


def test_first_run_indexes_and_reports_skipped(cfg):
    s = ingest(cfg)
    assert (s.files, s.new, s.unchanged) == (2, 2, 0)
    assert s.chunks == 3                                    # 1 docx section + 2 csv rows
    reasons = dict(s.skipped)
    assert reasons["notes.txt"] == "unsupported extension" and "broken.pdf" in reasons


def test_second_run_skips_unchanged(cfg):
    ingest(cfg); s2 = ingest(cfg)
    assert s2.run_no == 2 and s2.unchanged == 2 and s2.reindexed == 0
    assert "run 2: 2 unchanged, 0 re-indexed" in s2.headline()


def test_changed_file_is_reindexed_and_deleted_file_removed(cfg):
    ingest(cfg)
    root = Path(cfg.ingest.corpus_dir)
    with open(root / "b.csv", "a", newline="") as f: csv.writer(f).writerow(["new?", "row"])
    s = ingest(cfg)
    assert s.changed == 1 and s.unchanged == 1 and s.chunks == 4
    (root / "b.csv").unlink()
    s = ingest(cfg)
    assert s.removed == 1 and s.chunks == 1


def test_ids_are_stable_across_rebuilds(cfg):
    from eka.store import Store
    ingest(cfg); st = Store(cfg.path(cfg.ingest.db_path)); a = [r["id"] for r in st.load_all()[0]]; st.close()
    ingest(cfg, reset=True); st = Store(cfg.path(cfg.ingest.db_path)); b = [r["id"] for r in st.load_all()[0]]
    assert a == b and len(set(a)) == len(a)


def test_csv_rows_become_chunks_with_metadata():
    units = [Unit("q: a", 1, "row 1", "faq"), Unit("q: b", 2, "row 2", "faq")]
    ch = make_chunks("csv/faq.csv", "csv", "faq", units, "h", 160, 30)
    assert [c.loc for c in ch] == ["row 1", "row 2"] and ch[0].id == f"{doc_id_for('csv/faq.csv')}-0000"
    assert ch[0].file_hash == "h" and ch[0].meta["rows"] == [1]


def test_split_words_respects_limit_and_overlap():
    text = " ".join(f"Sentence number {i} is here." for i in range(60))
    parts = split_words(text, 40, 8)
    assert len(parts) > 1 and all(len(p.split()) <= 48 for p in parts)
