# Knowledge Assistant - what the "faithfulness score" means for your business (one page)

**What it is.** Faithfulness measures how much of what the assistant says is actually backed by your own documents.
We take every statement in an answer and check whether the supporting text it was given contains it. A score of **0.85 means
at least 85 out of 100 statements are supported by the sources**; the rest might be rephrasing, or in the worst case unsupported.

**Why it matters.**
| Risk | Without a faithfulness target | With it |
|---|---|---|
| Wrong policy advice (leave, expenses, security) | Employees act on invented rules | Answers restricted to company documents |
| Audit and compliance | No trail for an answer | Every answer names file and page, e.g. `[leave_policy.pdf, p.4]` |
| Trust | One bad answer ends adoption | Low-confidence questions get an honest "I could not find this" |

**Three safety nets behind the score.**
1. *Citation check:* an answer without a valid source from the retrieved documents is replaced by the fallback message - invented sources are stripped.
2. *Confidence value:* each answer carries a 0-1 confidence; low values trigger the fallback.
3. *Regular testing:* a 20-question golden set is re-run after every change; releases that drop below the target are not shipped.

**What 0.85 does not mean.** It is not "85% accuracy". It measures *grounding*, not whether the document itself is current -
outdated documents produce faithful but outdated answers. Document owners remain responsible for content.

**Our result.** Faithfulness: **[fill in from `eval/run_ragas.py --mode ragas`]** (target > 0.85). Other measures: context precision
[..], context recall [..], answer relevancy [..].

**Recommended use.** Start with low-risk topics (HR, IT, product FAQs), keep a "report a wrong answer" link, review the lowest-confidence
questions monthly, and refresh the index automatically (incremental indexing re-processes only changed files).
