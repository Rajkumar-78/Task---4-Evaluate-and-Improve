# Experiment log - evaluation-driven improvement

**Dataset:** `eval/golden_dataset.json` - 20 questions (18 answerable with key facts + expected source files, 2 unanswerable).
**Target:** faithfulness > 0.85.
**Harness:** `python eval/run_experiments.py` (raw table: `docs/experiment_log.auto.md`), final judge: `python eval/run_ragas.py --mode ragas`.

> **Read this first - what the numbers are.** The build environment had no network, no model downloads and no API key, so the
> loop below ran with the offline fallbacks (hashing embedder, lexical reranker, *extractive* generator). Metrics marked * are
> **offline proxies** that reuse RAGAS metric names; they are not RAGAS scores. Because the extractive generator copies sentences from
> the context, proxy faithfulness is trivially 1.00 - **it says nothing about whether the 0.85 target is met with Claude as the
> generator.** The first action on your machine is `python eval/run_ragas.py --mode ragas` and pasting the result in the table at the bottom.
> The *retrieval-side* findings (chunking, value formatting, hybrid, reranker, abstention trade-off) do transfer.

## Experiments (each changes one lever on top of the previous one)

| # | Change | Hypothesis | Result (fact hit / ctx precision*) | Decision |
|---|---|---|---|---|
| E0 | Baseline: vector only, 5 CSV rows per chunk, answer threshold 0.05 | - | 0.89 / 0.87 | start |
| E1 | **Chunking**: 1 CSV row = 1 chunk | Smaller chunks give precise citations and stop unrelated rows diluting the match | 0.89 / 0.91 (G17 Berlin phone no longer abstains) | keep |
| E2 | **CSV values humanised** (`4200` -> `$4,200`) | Users ask "$4,200", rows say 4200 | 0.92 / 0.94 (G14 gains the price) | keep |
| E3 | **Hybrid** BM25 + vector (RRF k=60) | Exact tokens (codes, numbers) are missed by vectors | 0.97 / 0.95 | keep |
| E4 | **Reranker** top 50 -> 5 | Pair scoring fixes ordering | 0.97 / 0.96 | keep |
| E5 | **Query rewriting** | Expands slang (PTO, WFH) | no change on this set | keep optional, default off |
| E6 | Answer threshold 0.05 -> 0.30 | Block weak retrievals | no change (scores of real hits are far above 0.30) | keep 0.15 |
| E7 | Context chunks sent to LLM 5 -> 3 | Less noise, fewer tokens | precision 0.98, recall unchanged | **keep (default 3)** |
| S0 | Query-coverage gate 0.60 | Abstain when key query terms are absent from context | abstention 0.50 -> 1.00 **but** G08 wrongly refused, fact hit 0.97 -> 0.92 | **rejected** (left as optional `min_query_coverage`) |
| S1/S2 | BM25 weight 2.0 / 0.5 | Tune hybrid weight | identical results | keep 1.0 / 1.0 |

Threshold sweep for S0 (0.3 ... 0.7): no value gives perfect abstention with zero false refusals (0.5 = no effect, 0.6 = 1 false refusal, 0.7 = 2).

## Failure analysis (final config, offline)

| Q | Symptom | Root cause | Fix / next step |
|---|---|---|---|
| G14 | Only half of the facts (price yes, 40 Gbps no) | Facts live in two files; the extractive generator answers from one sentence per chunk | A real LLM synthesises across chunks. Re-check under RAGAS; if still low raise `max_context_chunks` to 4 |
| G20 | "Pet insurance?" answered with the health-insurance sentence | Lexical overlap on "insurance/benefit"; the answerer cannot tell "pet" is absent | With Claude the prompt rule 4 handles this; offline gate trade-off documented in S0 |
| Retrieval ablation | Vector-only misses paraphrases (lodging vs hotel) | Hashing embedder is lexical | Use `sentence-transformers` (auto-detected); expect Hit@5 for vector-only to rise |

## If RAGAS faithfulness is below 0.85 with Claude - ordered playbook
1. Read the lowest-scoring claims in `docs/eval_latest.json`; label each as *unsupported*, *over-generalised* or *wrong chunk*.
2. **Prompt**: stricter rule "one fact per sentence, copy numbers verbatim", temperature 0 (already set).
3. **Context**: reduce to top 3 chunks / increase reranker weight; set `min_query_coverage` 0.5.
4. **Chunking**: if claims straddle sections, set `chunk_words` 120 and re-ingest (incremental).
5. **Hybrid weight**: sweep `bm25_weight` 0.5-2.0.
6. Re-run, append a row below. Stop when > 0.85 on two consecutive runs.

## RAGAS run log (fill in on your machine)

| Run | Config | Faithfulness | Answer relevancy | Context precision | Context recall | Note |
|---|---|---|---|---|---|---|
| R0 | default (hybrid+rerank, ctx 3) | _tbd_ | _tbd_ | _tbd_ | _tbd_ | first real run |
| R1 | _after fix 1_ | | | | | |
