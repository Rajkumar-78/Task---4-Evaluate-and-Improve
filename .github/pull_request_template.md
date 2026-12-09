## What
Enterprise Knowledge Assistant: RAG over 52 company documents (PDF/DOCX/CSV) with hybrid search, reranking, inline citations, FastAPI service and evaluation.

## Changes
- Corpus + incremental ingestion (hash-based; 2nd run: 52 unchanged, 0 re-indexed)
- Hybrid retrieval (vector + BM25, RRF) + cross-encoder reranker (top 50 -> 5), all switchable in `config.yaml`
- Citations `[file, p.N]` + validator; `POST /ask`, `GET /health`, API key, web page, Swagger
- Golden dataset (20 Q), RAGAS runner, experiment log, README

## How to test
```bash
pip install -r requirements.txt && python scripts/ingest.py --twice && pytest -q
EKA_API_KEY=dev ./scripts/serve.sh        # http://localhost:8000
python eval/run_ragas.py --mode ragas     # needs ANTHROPIC_API_KEY
```

## Checklist
- [ ] `pytest` green (49 tests)  - [ ] RAGAS faithfulness > 0.85 (paste numbers)  - [ ] README updated  - [ ] no secrets committed

## Reviewer notes
Offline fallbacks (hashing embedder, lexical reranker, extractive LLM) are used when models/keys are absent; metrics from them are labelled *proxy*.
