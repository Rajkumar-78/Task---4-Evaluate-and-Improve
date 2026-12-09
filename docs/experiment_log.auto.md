# Raw experiment results (auto-generated)

| Experiment | Faithfulness* | Ans. relevancy* | Ctx precision* | Ctx recall* | Fact hit rate | Abstention acc. | ms/q |
|---|---|---|---|---|---|---|---|
| E0 baseline: vector only, 5 CSV rows/chunk, low threshold | 1.00 | 0.42 | 0.87 | 1.00 | 0.89 | 0.50 | 1 |
| E1 chunking: 1 CSV row per chunk | 1.00 | 0.44 | 0.91 | 1.00 | 0.89 | 0.50 | 1 |
| E2 CSV values humanised ($4,200 not 4200) | 1.00 | 0.44 | 0.94 | 1.00 | 0.92 | 0.50 | 1 |
| E3 + BM25 hybrid (RRF) | 1.00 | 0.45 | 0.95 | 1.00 | 0.97 | 0.50 | 1 |
| E4 + reranker (top 50 -> 5) | 1.00 | 0.46 | 0.96 | 1.00 | 0.97 | 0.50 | 2 |
| E5 + query rewriting | 1.00 | 0.46 | 0.96 | 1.00 | 0.97 | 0.50 | 2 |
| E6 answer threshold 0.05 -> 0.30 | 1.00 | 0.46 | 0.96 | 1.00 | 0.97 | 0.50 | 2 |
| E7 context chunks sent to LLM 5 -> 3 | 1.00 | 0.45 | 0.98 | 1.00 | 0.97 | 0.50 | 2 |
| S0 query-coverage gate 0.60 (REJECTED: 1 false abstain) | 1.00 | 0.43 | 0.98 | 1.00 | 0.92 | 1.00 | 2 |
| S1 hybrid weight bm25=2.0, vector=1.0 | 1.00 | 0.45 | 0.98 | 1.00 | 0.97 | 0.50 | 2 |
| S2 hybrid weight bm25=0.5, vector=1.0 | 1.00 | 0.45 | 0.98 | 1.00 | 0.97 | 0.50 | 2 |
| S3 no rewrite (ablate E4) | 1.00 | 0.45 | 0.98 | 1.00 | 0.97 | 0.50 | 2 |

*offline proxy metrics (same names as RAGAS, NOT RAGAS scores)
