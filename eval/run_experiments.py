#!/usr/bin/env python3
"""Evaluation-driven improvement loop. Each experiment changes ONE lever on top of the previous best.
Writes docs/experiment_log.auto.md (raw table) - the human analysis lives in docs/experiment_log.md.
Uses offline proxy metrics; swap `--mode ragas` in run_ragas.py for the final numbers with a real judge."""
import json, math, sys, time
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from eka.config import Config
from eka.evaluation import load_golden, run_golden, summarise
from eka.generation import Answerer
from eka.ingest import ingest
from eka.retriever import Retriever

BASE = dict(retrieval=dict(use_vector=True, use_bm25=False, use_reranker=False, use_query_rewrite=False),
            generation=dict(min_confidence=0.05, max_context_chunks=5), ingest=dict(csv_rows_per_chunk=5, humanize_values=False))
STEPS = [
 ("E0 baseline: vector only, 5 CSV rows/chunk, low threshold", {}),
 ("E1 chunking: 1 CSV row per chunk",                          dict(ingest=dict(csv_rows_per_chunk=1))),
 ("E2 CSV values humanised ($4,200 not 4200)",                  dict(ingest=dict(humanize_values=True))),
 ("E3 + BM25 hybrid (RRF)",                                    dict(retrieval=dict(use_bm25=True))),
 ("E4 + reranker (top 50 -> 5)",                               dict(retrieval=dict(use_reranker=True))),
 ("E5 + query rewriting",                                      dict(retrieval=dict(use_query_rewrite=True))),
 ("E6 answer threshold 0.05 -> 0.30",                          dict(generation=dict(min_confidence=0.30))),
 ("E7 context chunks sent to LLM 5 -> 3",                      dict(generation=dict(max_context_chunks=3))),
]
SIDE = [  # side experiments around the final config (not cumulative)
 ("S0 query-coverage gate 0.60 (REJECTED: 1 false abstain)", dict(generation=dict(min_query_coverage=0.60))),
 ("S1 hybrid weight bm25=2.0, vector=1.0", dict(retrieval=dict(bm25_weight=2.0))),
 ("S2 hybrid weight bm25=0.5, vector=1.0", dict(retrieval=dict(bm25_weight=0.5))),
 ("S3 no rewrite (ablate E4)",             dict(retrieval=dict(use_query_rewrite=False))),
]

def merge(a, b):
    a = json.loads(json.dumps(a))
    for k, v in b.items(): a.setdefault(k, {}).update(v)
    return a

def run(name, ov, golden):
    cfg = Config.load(None, env=False, overrides=ov)
    n = f"{cfg.ingest.csv_rows_per_chunk}{int(cfg.ingest.humanize_values)}"
    cfg = cfg.with_overrides(ingest=dict(db_path=f"data/index/exp_csv{n}.sqlite"), embedding=dict(backend="hashing"),
                             retrieval=dict(reranker_backend="lexical"), generation=dict(backend="extractive"))
    ingest(cfg)                                    # incremental: only the first call per db does work
    ans = Answerer(cfg, Retriever(cfg))
    t0 = time.perf_counter(); res = run_golden(ans, golden); ms = (time.perf_counter() - t0) * 1000 / len(golden)
    s = summarise(res, golden); s["ms_per_q"] = ms
    return name, s, res

def main():
    golden = load_golden(ROOT / "eval/golden_dataset.json")
    rows, cur, results = [], BASE, {}
    for name, delta in STEPS:
        cur = merge(cur, delta); n, s, res = run(name, cur, golden); rows.append((n, s)); results[n] = res
    final = cur
    for name, delta in SIDE:
        n, s, _ = run(name, merge(final, delta), golden); rows.append((n, s))
    f = lambda v: "n/a" if isinstance(v, float) and math.isnan(v) else f"{v:.2f}"
    md = ["| Experiment | Faithfulness* | Ans. relevancy* | Ctx precision* | Ctx recall* | Fact hit rate | Abstention acc. | ms/q |", "|---|---|---|---|---|---|---|---|"]
    for n, s in rows:
        md.append(f"| {n} | {f(s['faithfulness'])} | {f(s['answer_relevancy'])} | {f(s['context_precision'])} | {f(s['context_recall'])} | "
                  f"{f(s['fact_hit_rate'])} | {f(s['abstention_accuracy'])} | {s['ms_per_q']:.0f} |")
    table = "\n".join(md) + "\n\n*offline proxy metrics (same names as RAGAS, NOT RAGAS scores)\n"
    print(table)
    (ROOT / "docs/experiment_log.auto.md").write_text("# Raw experiment results (auto-generated)\n\n" + table)
    # failure analysis of the baseline vs final
    first, last = results[STEPS[0][0]], results[STEPS[-1][0]]
    print("\nFAILURES baseline:"); [print(" ", r.id, "| fact_hit", r.fact_hit_rate, "| fb", r.fallback, "|", r.answer[:110]) for r in first if r.fact_hit_rate < 1 and r.id not in ("G19", "G20")]
    print("FAILURES final:"); [print(" ", r.id, "| fact_hit", r.fact_hit_rate, "| fb", r.fallback, "|", r.answer[:110]) for r in last if r.fact_hit_rate < 1]
    keys = [("faithfulness", "Faithfulness*"), ("answer_relevancy", "Answer relevancy*"), ("context_precision", "Context precision*"),
            ("context_recall", "Context recall*"), ("fact_hit_rate", "Fact hit rate"), ("abstention_accuracy", "Abstention accuracy")]
    b, a_ = rows[0][1], rows[len(STEPS) - 1][1]
    ba = ["| Metric | Before (E0 baseline) | After (final) | Change |", "|---|---|---|---|"]
    for k, lab in keys:
        ba.append(f"| {lab} | {f(b[k])} | {f(a_[k])} | {a_[k]-b[k]:+.2f} |")
    (ROOT / "docs/before_after.md").write_text("# Before / after (18 answerable + 2 unanswerable golden questions)\n\n" + "\n".join(ba) +
        "\n\n*offline proxy metrics, NOT RAGAS scores. Re-run `python eval/run_ragas.py --mode ragas` for judged values.\n")
    (ROOT / "docs/experiment_final_config.json").write_text(json.dumps(final, indent=1))

if __name__ == "__main__": main()
