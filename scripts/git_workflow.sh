#!/usr/bin/env bash
# Branch -> commits -> PR -> merge workflow for the weekly project.   Run inside your repo clone.
#   ./scripts/git_workflow.sh start      # creates feature/knowledge-assistant
#   ./scripts/git_workflow.sh commit-p1  # commits Part 1 in logical steps
#   ./scripts/git_workflow.sh commit-p2  # commits Part 2
#   ./scripts/git_workflow.sh pr         # pushes + opens the PR (needs GitHub CLI `gh`)
set -euo pipefail
BR=feature/knowledge-assistant
case "${1:-}" in
  start)     git checkout -b "$BR" ;;
  commit-p1) git add config.yaml requirements.txt scripts/generate_corpus.py data/corpus sources.md src/eka/{config,loaders,chunking,embeddings,store,ingest}.py scripts/ingest.py tests/test_ingest.py
             git commit -m "feat(ingest): 52-file corpus, hashed incremental indexing, CSV row chunks"
             git add src/eka/{bm25,fusion,reranker,query_rewrite,retriever}.py tests/test_rrf.py tests/test_config.py tests/test_retriever.py eval/ablation_questions.json eval/run_ablation.py docs/ablation_results.*
             git commit -m "feat(retrieval): hybrid BM25+vector RRF, reranker, switchable config, ablation" ;;
  commit-p2) git add src/eka/{llm,citations,generation,api}.py static scripts/serve.sh tests/test_citations.py tests/test_api.py
             git commit -m "feat(api): inline citations + validator, POST /ask, /health, API key, web demo"
             git add src/eka/evaluation.py eval docs README.md
             git commit -m "feat(eval): golden set, RAGAS runner, experiment log, README" ;;
  pr)        git push -u origin "$BR"
             gh pr create --base main --head "$BR" --title "Enterprise Knowledge Assistant (RAG)" --body-file .github/pull_request_template.md
             echo "After review:  gh pr merge --squash --delete-branch" ;;
  *) echo "usage: $0 {start|commit-p1|commit-p2|pr}"; exit 1 ;;
esac
