# Evidence retrieval and local answers

On 56 answerable held-out questions, BM25 reached **93.8%** Recall@5, hybrid reached **97.3%**, and reranked hybrid reached **97.3%**. The paired reranked change from BM25 was **+3.6 percentage points** (95% cluster bootstrap interval +0.0 to +9.4, 2,000 valid resamples). Across all 70 questions, median retrieval took 2.0 ms for BM25 and 8,877.5 ms for reranked hybrid. All labels are provisional. The interval includes zero. The data do not establish an improvement. Normalized answer exact match was 8.9% with BM25 and 8.9% with reranking.

## Development choices

Thirty questions were used for selection, including 24 with labeled evidence. The complete trial settings, token limits, cold load and index costs are in [development.json](../results/development.json). Rows labeled pack3 and pack8 change only the number of retained passages. The other rows use five.

| System | R1 | R3 | R5 | MRR | packed |
| --- | --- | --- | --- | --- | --- |
| bge | 54.2% | 83.3% | 91.7% | 70.6% | 91.7% |
| e5 | 62.5% | 83.3% | 91.7% | 76.8% | 91.7% |
| bm25 | 39.6% | 62.5% | 79.2% | 57.4% | 79.2% |
| 256 | 45.8% | 87.5% | 87.5% | 67.4% | 87.5% |
| rerank | 50.0% | 95.8% | 100.0% | 74.0% | 100.0% |
| 128 | 47.9% | 70.8% | 85.4% | 64.8% | 85.4% |
| 512 | 58.3% | 95.8% | 100.0% | 77.9% | 100.0% |
| semantic | 56.2% | 77.1% | 87.5% | 70.4% | 87.5% |
| pack3 | 58.3% | 95.8% | 100.0% | 77.9% | 95.8% |
| pack8 | 58.3% | 95.8% | 100.0% | 77.9% | 100.0% |

BGE and E5 tied at rank five. E5 won by reciprocal rank. Hybrid selected 512-token windows, with 5 passages under a 2,000-token budget. More passages need not yield more facts once the budget fills. The development reranker trial used 256-token windows. The common reader margin of -10 maximized development balanced accuracy with ties resolved by coverage, then higher threshold. See [the calibration grid](../results/freeze.json).

## Matched test comparison

| System | R1 | R3 | R5 | R10 | MRR | all5 | nDCG10 | packed |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| bm25 | 66.1% | 84.8% | 93.8% | 96.4% | 78.6% | 92.9% | 82.2% | 92.0% |
| hybrid | 68.8% | 95.5% | 97.3% | 100.0% | 83.7% | 96.4% | 86.7% | 97.3% |
| rerank | 83.9% | 95.5% | 97.3% | 100.0% | 91.2% | 96.4% | 92.6% | 97.3% |

R@k is mean required-group coverage. all5 requires every fact at rank five. Binary nDCG uses all matching chunks in the shared pool as its ideal set. MRR and nDCG are expressed as percentages. Unknown alternatives are uncredited. Comparisons other than the primary are exploratory.

| Contrast | Recall@5 change in points | Paired 95% interval | Valid draws |
| --- | --- | --- | --- |
| rerank-bm25 | +3.6 | +0.0 to +9.4 | 2000 |
| hybrid-bm25 | +3.6 | -3.3 to +11.1 | 2000 |
| rerank-hybrid | +0.0 | -5.5 to +5.1 | 2000 |

## When did search help?

These slices are exploratory. A single question can dominate a small category.

| Question type | n | BM25 | Hybrid | Reranked | Better / equal / worse than BM25 |
| --- | --- | --- | --- | --- | --- |
| comparison | 2 | 75.0% | 75.0% | 75.0% | 0 / 2 / 0 |
| date | 3 | 66.7% | 100.0% | 100.0% | 1 / 2 / 0 |
| fact | 40 | 95.0% | 100.0% | 97.5% | 1 / 39 / 0 |
| field | 7 | 100.0% | 100.0% | 100.0% | 0 / 7 / 0 |
| multi | 1 | 100.0% | 100.0% | 100.0% | 0 / 1 / 0 |
| number | 3 | 100.0% | 66.7% | 100.0% | 0 / 3 / 0 |
| All | 56 | 93.8% | 97.3% | 97.3% | 2 / 54 / 0 |

**q040** · Which code marks a request sent to the wrong server?  Evidence recall from BM25 through fusion to reranking was 0.0% → 100.0% → 100.0%. The reader returned “client error response](/en-US/docs/Web/HTTP/Reference/Status#client_error_responses) status code”.

## Reader and abstention

| System | em | f1 | numeric | coverage | em_answered | f1_answered | validity | support_proxy |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| bm25 | 8.9% | 15.3% | 33.3% | 82.1% | 10.9% | 18.7% | 100.0% | 7.4% |
| rerank | 8.9% | 15.6% | 33.3% | 83.9% | 10.6% | 18.6% | 100.0% | 7.1% |

| System | precision | recall | abstention_f1 | false_answer | false_refusal |
| --- | --- | --- | --- | --- | --- |
| bm25 | 41.2% | 50.0% | 45.2% | 50.0% | 17.9% |
| rerank | 43.8% | 50.0% | 46.7% | 50.0% | 16.1% |

BM25 answered 46 of 56 answerable questions and wrongly refused 10. It refused 7 of 14 absent questions and falsely answered 7. The number/unit subset contained 3 questions. 54 of 54 claim citations validated structurally and 4 passed the strict automatic support proxy. All returned claims have citations by construction. Reader input and response tokens totaled 150,812 and 309.

Reranked hybrid answered 47 of 56 answerable questions and wrongly refused 9. It refused 7 of 14 absent questions and falsely answered 7. The number/unit subset contained 3 questions. 56 of 56 claim citations validated structurally and 4 passed the strict automatic support proxy. All returned claims have citations by construction. Reader input and response tokens totaled 150,849 and 432.

Exact match and token F1 charge wrong refusals as zero. The numeric proxy compares ordered numbers and recognized measurements. The support proxy checks overlap of quoted intervals with gold evidence and requires all claim tokens in the reference. It cannot judge entailment. Literal IDs, formatting, synonymous phrasing and additional correct context affect these scores. No human or RAGAS judgments are included.

## Inspecting failures

Examples below are the first observed reranked case in each available category. Read the quotes in [records.json](../results/records.json) alongside [the labels](../data/eval/questions.jsonl). A mismatch is a review flag.

**Missing evidence · q034**  Which two codes flag excessive request body size and URI length respectively?

The reference is “413 414”. The reader returned “charset=UTF-8 · HTTPStatus("414", "414 URI Too Long")”. Top five files were 431.md, 431.md, 414.md, 414.md, 507.md.

**Reference mismatch · q001**  Which status acknowledges the beginning of a request without rejecting it yet?

The reference is “100”. The reader returned “The server”. Top five files were 100.md, 411.md, 202.md, 403.md, 501.md.

**False refusal · q005**  Give the codes for completed resource creation and a job merely accepted for processing.

The reference is “201 202”. The reader returned “Question out of context.”. Top five files were 202.md, 201.md, 307.md, 506.md, 200.md.

**False answer · q081**  What default retry delay does the Firefox mobile app use for 429?

The reference is “Question out of context.”. The reader returned “Too Many Requests”. Top five files were 429.md, 429.md, 503.md, 428.md, 426.md.

## Cost

| System | Retrieval median / p95 | Reader median / p95 | Total median / p95 |
| --- | --- | --- | --- |
| bm25 | 2.0 / 13.3 ms | 3,080.6 / 12,235.8 ms | 3,122.7 / 12,255.7 ms |
| hybrid | 22.1 / 93.2 ms | N/A | N/A |
| rerank | 8,877.5 / 23,529.9 ms | 3,245.8 / 7,147.3 ms | 12,824.5 / 33,101.6 ms |

Single-query CPU inference on a shared AMD EPYC 7763 guest with a two-core quota and 8 GiB memory limit. Other checks overlapped parts of the run. Cold model loading took 5.4 s. Building 117 chunks took 129.1 s. The exact FAISS index occupied 179,757 serialized bytes alongside 10,393 lexical term-document entries. Process peak RSS reached 1582.9 MiB for the combined study. This cannot isolate per-mode marginal RAM. No GPU memory was used. All observations are uncached. End-to-end is the sum of measured retrieval, packing and reading stages, excluding scoring, disk writes and UI. The completed run recorded 0 system failures.

## Interpretation and limits

The collection contains similar HTTP response descriptions. Many questions ask for status numbers and some references are header rows. This favors certain retrieval cues and does not establish general document QA performance. Review the 100 drafts, adjudicate near misses, and collect fresh held-out labels covering tables, scans, negation and conflicting revisions. The live app has additional support checks exercised separately on synthetic PDFs. No accuracy on private uploads is implied.

Sources include [the run](../results/run.json), [summaries and paired intervals](../results/summary.json), [timing](../results/timing.csv), [failures](../results/failures.json), [question review](../data/eval/review.csv) and [license details](ATTRIBUTION.md).
