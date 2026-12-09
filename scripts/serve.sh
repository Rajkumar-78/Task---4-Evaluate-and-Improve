#!/usr/bin/env bash
# EKA_API_KEY=secret ./scripts/serve.sh   -> http://localhost:8000  (Swagger at /docs)
set -e; cd "$(dirname "$0")/.."
: "${EKA_API_KEY:?set EKA_API_KEY first}"
exec env PYTHONPATH=src uvicorn eka.api:app_factory --factory --host 0.0.0.0 --port "${PORT:-8000}"
