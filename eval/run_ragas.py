#!/usr/bin/env python3
"""Evaluate the assistant on the 20-question golden dataset.

  python eval/run_ragas.py --mode offline   # deterministic proxies, no key needed (CI / quick loop)
  python eval/run_ragas.py --mode ragas     # REAL RAGAS: needs `pip install ragas langchain-anthropic langchain-huggingface`
                                            #             and ANTHROPIC_API_KEY (Claude is the judge LLM)
Target: faithfulness > 0.85.
"""
import argparse, json, math, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from eka.config import Config
from eka.evaluation import load_golden, run_golden, summarise, to_json
from eka.generation import Answerer

TARGET = 0.85


def ragas_scores(results, golden):
    """Real RAGAS (v0.2+ API). Not executed in the offline build environment - run it with your own key."""
    try:
        from ragas import EvaluationDataset, evaluate
        from ragas.embeddings import LangchainEmbeddingsWrapper
        from ragas.llms import LangchainLLMWrapper
        from ragas.metrics import Faithfulness, LLMContextPrecisionWithReference, LLMContextRecall, ResponseRelevancy
        from langchain_anthropic import ChatAnthropic
        from langchain_huggingface import HuggingFaceEmbeddings
    except ImportError as e:
        sys.exit(f"RAGAS mode needs extra packages ({e}). pip install ragas langchain-anthropic langchain-huggingface")
    cfg = Config.load()
    llm = LangchainLLMWrapper(ChatAnthropic(model=cfg.generation.model, temperature=0))
    emb = LangchainEmbeddingsWrapper(HuggingFaceEmbeddings(model_name=cfg.embedding.model))
    rows = [dict(user_input=r.question, response=r.answer, retrieved_contexts=r.contexts, reference=g["reference"])
            for r, g in zip(results, golden) if g["answerable"] and not r.fallback]
    res = evaluate(EvaluationDataset.from_list(rows),
                   metrics=[Faithfulness(), ResponseRelevancy(), LLMContextPrecisionWithReference(), LLMContextRecall()],
                   llm=llm, embeddings=emb)
    df = res.to_pandas()
    col = lambda *names: next((float(df[n].mean()) for n in names if n in df), float("nan"))
    return {"faithfulness": col("faithfulness"), "answer_relevancy": col("answer_relevancy"),
            "context_precision": col("llm_context_precision_with_reference", "context_precision"),
            "context_recall": col("context_recall")}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", choices=["offline", "ragas"], default="offline")
    ap.add_argument("--out", default="docs/eval_latest.json")
    a = ap.parse_args()
    cfg = Config.load(); golden = load_golden(ROOT / "eval/golden_dataset.json")
    results = run_golden(Answerer(cfg), golden)
    summary = summarise(results, golden)
    if a.mode == "ragas":
        summary.update(ragas_scores(results, golden)); summary["metric_source"] = "ragas"
    else:
        summary["metric_source"] = "offline-proxy"
    print(json.dumps({k: (round(v, 3) if isinstance(v, float) and not math.isnan(v) else v) for k, v in summary.items()}, indent=2))
    ok = summary["faithfulness"] > TARGET
    print(f"faithfulness {summary['faithfulness']:.3f} -> {'PASS' if ok else 'BELOW TARGET'} (target > {TARGET}, source: {summary['metric_source']})")
    (ROOT / a.out).write_text(json.dumps({"summary": summary, "items": to_json(results)}, indent=1, default=str))

if __name__ == "__main__": main()
