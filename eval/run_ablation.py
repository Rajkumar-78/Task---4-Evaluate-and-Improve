#!/usr/bin/env python3
"""Compare 4 retrieval configurations on 10 questions (Hit@5 + latency).   python eval/run_ablation.py"""
import json, statistics, sys, time
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from eka.config import Config
from eka.retriever import Retriever

CONFIGS = [
    ("1. Vector only",           dict(use_vector=True,  use_bm25=False, use_reranker=False)),
    ("2. Hybrid (vector+BM25 RRF)", dict(use_vector=True,  use_bm25=True,  use_reranker=False)),
    ("3. Vector + reranker",     dict(use_vector=True,  use_bm25=False, use_reranker=True)),
    ("4. Hybrid + reranker",     dict(use_vector=True,  use_bm25=True,  use_reranker=True)),
]
EXTRA = [("5. (bonus) Hybrid + reranker + query rewrite", dict(use_vector=True, use_bm25=True, use_reranker=True, use_query_rewrite=True))]


def evaluate(r: Retriever, name, ov, qs, repeats=5):
    hits5 = hit1 = 0; rr = []; lat = []; misses = []
    for q in qs:
        res = None; times = []
        for _ in range(repeats):
            t0 = time.perf_counter(); res = r.retrieve(q["question"], top_k=5, **ov); times.append((time.perf_counter() - t0) * 1000)
        lat.append(statistics.median(times))
        files = [h.chunk["file"] for h in res.hits]
        pos = next((i for i, f in enumerate(files, 1) if f in q["expected_files"]), None)
        hits5 += pos is not None; hit1 += pos == 1; rr.append(1 / pos if pos else 0.0)
        if pos is None: misses.append(q["id"])
    n = len(qs)
    return dict(config=name, hit5=hits5 / n, hit1=hit1 / n, mrr=sum(rr) / n, latency_ms=statistics.mean(lat), misses=misses)


def main():
    cfg = Config.load()
    qs = json.loads((ROOT / "eval/ablation_questions.json").read_text())
    r = Retriever(cfg)
    print(f"embedder={r.embedder.name} reranker={r.reranker.name} chunks={len(r.rows)}")
    rows = [evaluate(r, n, ov, qs) for n, ov in CONFIGS + EXTRA]
    md = ["| Configuration | Hit@5 | Hit@1 | MRR | Latency (ms/query) |", "|---|---|---|---|---|"]
    for x in rows:
        md.append(f"| {x['config']} | {x['hit5']:.0%} ({round(x['hit5']*len(qs))}/{len(qs)}) | {x['hit1']:.0%} | {x['mrr']:.2f} | {x['latency_ms']:.1f} |")
    table = "\n".join(md)
    print(table)
    for x in rows:
        if x["misses"]: print("  misses", x["config"], x["misses"])
    out = ROOT / "docs" / "ablation_results.md"
    out.write_text(f"# Retrieval ablation (10 questions)\n\nembedder: `{r.embedder.name}`, reranker: `{r.reranker.name}`, chunks: {len(r.rows)}\n\n{table}\n", encoding="utf-8")
    (ROOT / "docs" / "ablation_results.json").write_text(json.dumps(rows, indent=2))

if __name__ == "__main__": main()
