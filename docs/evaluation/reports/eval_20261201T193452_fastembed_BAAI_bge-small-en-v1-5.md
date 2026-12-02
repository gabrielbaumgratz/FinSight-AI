# Evaluation report — finsight_synthetic_v1

- Date (UTC): 2026-12-01T19:34:52.826911+00:00
- Embedding model: `fastembed/BAAI/bge-small-en-v1.5`
- Questions: 27 (5 unanswerable)
- Corpus: synthetic reports of fictional companies (`app/evaluation/corpus.py`)

## Retrieval (answerable questions)

| Configuration | Recall@1 | Recall@3 | Recall@5 | Recall@10 | Precision@5 | MRR | nDCG@5 | nDCG@10 | p50 latency ms |
|---|---|---|---|---|---|---|---|---|---|
| vector_only | 0.795 | 0.932 | 1.000 | 1.000 | 0.291 | 0.913 | 0.885 | 0.902 | 15 |
| fts_only | 0.727 | 0.886 | 1.000 | 1.000 | 0.291 | 0.864 | 0.865 | 0.881 | 8 |
| hybrid_rrf_fusion_order | 0.682 | 0.932 | 0.955 | 1.000 | 0.273 | 0.835 | 0.822 | 0.860 | 17 |
| hybrid_rrf_heuristic | 0.750 | 0.932 | 1.000 | 1.000 | 0.291 | 0.890 | 0.874 | 0.891 | 20 |
| hybrid_rrf_cross_encoder | 0.773 | 0.977 | 1.000 | 1.000 | 0.291 | 0.909 | 0.884 | 0.902 | 1085 |
| hybrid_weighted_cross_encoder | 0.773 | 0.977 | 1.000 | 1.000 | 0.291 | 0.909 | 0.884 | 0.902 | 1405 |

## Generation — `mock/extractive-mock` (**MOCK** extractive provider, not an LLM)

| Metric | Value |
|---|---|
| faithfulness | 1.0 |
| citation_correctness | 0.4649 |
| context_relevance | 0.3328 |
| answer_relevance | 0.7955 |
| unanswerable_abstention_rate | 0.6 |
| false_abstention_rate | 0.1364 |
| invalid_citation_total | 0 |

### Per question

| id | answerable | status | abstained | citation correctness | answer relevance |
|---|---|---|---|---|---|
| q01 | True | grounded | False | 0.3333 | 0.5 |
| q02 | True | grounded | False | 0.5 | 1.0 |
| q03 | True | grounded | False | 0.3333 | 0.5 |
| q04 | True | insufficient_evidence | True | None | 0.0 |
| q05 | True | grounded | False | 0.5 | 1.0 |
| q06 | True | grounded | False | 0.3333 | 1.0 |
| q07 | True | grounded | False | 0.6667 | 0.5 |
| q08 | True | grounded | False | 0.3333 | 1.0 |
| q09 | True | grounded | False | 0.5 | 1.0 |
| q10 | True | insufficient_evidence | True | None | 0.0 |
| q11 | True | grounded | False | 0.6667 | 1.0 |
| q12 | True | grounded | False | 0.5 | 1.0 |
| q13 | True | insufficient_evidence | True | None | 0.0 |
| q14 | True | grounded | False | 0.5 | 1.0 |
| q15 | True | grounded | False | 0.5 | 1.0 |
| q16 | True | grounded | False | 0.5 | 1.0 |
| q17 | True | grounded | False | 0.5 | 1.0 |
| q18 | True | grounded | False | 0.5 | 1.0 |
| u01 | False | insufficient_evidence | True | None | None |
| u02 | False | grounded | False | None | None |
| u03 | False | grounded | False | None | None |
| u04 | False | insufficient_evidence | True | None | None |
| u05 | False | insufficient_evidence | True | None | None |
| q19 | True | grounded | False | 0.3333 | 1.0 |
| q20 | True | grounded | False | 0.3333 | 1.0 |
| q21 | True | grounded | False | 0.6667 | 1.0 |
| q22 | True | grounded | False | 0.3333 | 1.0 |
