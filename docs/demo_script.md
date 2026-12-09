# 7-minute demo script

| Min | Show | Say |
|---|---|---|
| 0:00-0:45 | `README.md` architecture diagram | Problem: 50+ documents in 3 formats; goal: answers with proof |
| 0:45-2:00 | `python scripts/ingest.py --reset --twice` | 52 files, 414 chunks; run 2 -> 52 unchanged, 0 re-indexed (hash manifest) |
| 2:00-3:15 | `python eval/run_ablation.py` | 4 configs; Hit@5 40% -> 70%; why hybrid + reranker is the default |
| 3:15-4:45 | `EKA_API_KEY=dev ./scripts/serve.sh`, open `/` | Ask leave, hotel, SEV1 questions; point at citations and confidence |
| 4:45-5:30 | Off-topic question + wrong key | Fallback message; 401; clear error messages |
| 5:30-6:30 | `docs/experiment_log.md`, `docs/before_after.md` | What failed, what we changed, what was rejected (coverage gate) |
| 6:30-7:00 | `pytest -q`, PR | 49 tests; RAGAS result + limitations; next steps |
