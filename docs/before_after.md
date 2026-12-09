# Before / after (18 answerable + 2 unanswerable golden questions)

| Metric | Before (E0 baseline) | After (final) | Change |
|---|---|---|---|
| Faithfulness* | 1.00 | 1.00 | +0.00 |
| Answer relevancy* | 0.42 | 0.45 | +0.03 |
| Context precision* | 0.87 | 0.98 | +0.11 |
| Context recall* | 1.00 | 1.00 | +0.00 |
| Fact hit rate | 0.89 | 0.97 | +0.08 |
| Abstention accuracy | 0.50 | 0.50 | +0.00 |

*offline proxy metrics, NOT RAGAS scores. Re-run `python eval/run_ragas.py --mode ragas` for judged values.
