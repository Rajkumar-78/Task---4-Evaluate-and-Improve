# Retrieval ablation (10 questions)

embedder: `hashing-1024`, reranker: `lexical-pair-scorer`, chunks: 414

| Configuration | Hit@5 | Hit@1 | MRR | Latency (ms/query) |
|---|---|---|---|---|
| 1. Vector only | 40% (4/10) | 30% | 0.35 | 0.2 |
| 2. Hybrid (vector+BM25 RRF) | 50% (5/10) | 20% | 0.32 | 0.5 |
| 3. Vector + reranker | 70% (7/10) | 20% | 0.40 | 0.9 |
| 4. Hybrid + reranker | 70% (7/10) | 20% | 0.39 | 1.2 |
| 5. (bonus) Hybrid + reranker + query rewrite | 70% (7/10) | 30% | 0.44 | 1.2 |
