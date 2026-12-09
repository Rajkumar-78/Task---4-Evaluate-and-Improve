#!/usr/bin/env python3
"""Ingest the corpus.   python scripts/ingest.py [--reset] [--twice]

--twice  runs ingestion two times in a row to prove incremental indexing (2nd run skips unchanged files).
"""
import argparse, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from eka.config import Config
from eka.ingest import ingest

ap = argparse.ArgumentParser()
ap.add_argument("--config", default="config.yaml")
ap.add_argument("--reset", action="store_true", help="drop the index first")
ap.add_argument("--twice", action="store_true", help="run twice to prove incremental behaviour")
a = ap.parse_args()
cfg = Config.load(a.config)
runs = 2 if a.twice else 1
for n in range(runs):
    s = ingest(cfg, reset=(a.reset and n == 0))
    print(s.report())
