# CiteLens interview guide

Use [the protocol](EVALUATION_PLAN.md), [the provisional results](../results/summary.json) and [the run metadata](../results/run.json) alongside these answers.

## 30 seconds

I built a local document question-answering app that highlights where each answer came from. I separated the problem of finding evidence from the problem of answering correctly. I compared keyword search, vector retrieval, rank fusion and a cross-encoder on a fixed collection of MDN pages. The key product decision is how much latency to spend finding a good passage when the reader might still choose the wrong words.

## 60 seconds

A user drops files into Streamlit and asks a question. Each page or section has stable character offsets. A keyword index helps with exact identifiers. A vector index finds paraphrases. Reciprocal rank fusion combines the two lists, and a small cross-encoder can score each question alongside a candidate passage. The reader can return a span or abstain. I check both the source text and the evidence actually shown to the reader.

I tested the stages separately. I wrote a plan before looking at test results, kept shared evidence together and measured how often every required fact appeared within a limited context. I also measured wrong refusals, answers to unsupported questions and latency. The questions are drafts pending owner review. I would use the results to prioritize error analysis before considering any public deployment.

## Two minutes

Imagine two support pages that describe different reasons a request might fail. They share most of their vocabulary. The difficult part is matching the distinction in the question to the right page and keeping the relevant sentence in the reader's context. A plausible answer with a real source can still be wrong.

I built CiteLens around that distinction. First the parser extracts text and keeps canonical offsets and source locations. Changing a file rebuilds the upload index. Lexical search preserves codes and measurements. For dense search I compared two small embedding models with different pooling and prompt conventions. I used exact inner products on normalized vectors because the collection fits easily in memory. I used rank fusion to avoid assuming that two score scales meant the same thing. The optional cross-encoder reads the query and passage together. It costs more because it cannot reuse a document vector for the whole computation.

I drafted one hundred questions including unanswerable near misses. I grouped shared evidence, set aside a development split and froze a held-out comparison. The primary metric gives each question equal weight and credits every required fact only once. I bootstrap paired evidence groups so that repeated source material does not masquerade as independent evidence. I check token budgets again after retrieval, since even a high-ranked passage can be clipped.

The reader uses extractive question answering to keep inference local and auditable. I would demonstrate an exact quote, a successful refusal and a failure side by side. The current evaluation uses one English web reference corpus, provisional annotations and a CPU runtime with variable load. Human relevance and entailment judgments are still necessary before generalizing to policy documents or scanned PDFs.

## Retrieval

1. **Why use MDN?** It provides maintained, licensed descriptions with overlapping terms, status identifiers and structured HTTP examples. It is a narrow domain and limits external validity.
2. **Why pin a commit?** Web pages evolve. An offset into a newer file can refer to different evidence. The downloader validates raw bytes before parsing.
3. **Why retain original block text?** Whitespace normalization changes offsets. A sparse position map helps trace canonical characters to the extracted block.
4. **Why use physical PDF page numbers?** Printed numbers can restart or skip pages. Physical positions give the owner a reproducible way to locate the passage.
5. **How do tables work?** Word rows carry assumed first-row headers. Markdown rows remain textual. PDF layout is uncertain and needs inspection.
6. **How are revisions handled?** Names identify logical documents and raw hashes identify versions. Exact canonical copies share search results while approximate duplicates remain available.
7. **Why keep identifiers intact?** A query for 4.3% has a different meaning from a query containing the separate integers 4 and 3.
8. **What is the baseline?** BM25Plus with zero delta. Frequency saturation and length normalization reduce the advantage of long repetitive passages.
9. **Why compare two dense models?** Their training, query conventions and pooling differ. Shared chunk boundaries help attribute changes to the embedding model.
10. **How do BGE and E5 differ here?** BGE receives a query instruction and uses the first hidden state. E5 receives typed prefixes and uses a masked mean.
11. **What does normalization buy?** The inner product of two unit vectors equals cosine similarity. Larger scores rank first.
12. **Why exact FAISS?** The collection is small. Exact search eliminates approximate-neighbor tuning and removes that source of missed evidence.
13. **Why token windows?** They constrain actual model inputs. Character counts alone miss punctuation, prefixes and subword expansion.
14. **Why overlap?** A fact can straddle a cut. Overlap helps recover it while consuming some index capacity and candidate diversity.
15. **What is semantic chunking?** Adjacent sentence embeddings determine possible cuts under length constraints. The same BGE model controls all semantic boundaries.
16. **Why reciprocal rank fusion?** It combines ordinal evidence without fitting a shared score scale. Each occurrence contributes the inverse of 60 plus its one-based rank.
17. **How do ties break?** Stable interval IDs provide a deterministic second sort key. Tiny numerical differences between platforms can still change ranks.
18. **Why rerank only the head?** Cross-attention must run again for each pair. A small candidate set bounds this cost but cannot recover an absent candidate.
19. **Why preserve the tail?** It keeps first-stage coverage and allows deeper ranks to be inspected without mixing logits and fusion scores in a new sort.
20. **What is the reranker overflow policy?** Overlapping pair windows are scored separately. The highest logit wins. More windows can give long passages more chances to score well.

## Evaluation

21. **What is a required group?** One necessary fact with one or more acceptable source spans. A comparison can require two independent groups.
22. **How does partial matching work?** A single chunk must cover at least half of a labeled interval from the same document version. Overlapping duplicates cannot earn duplicate credit.
23. **Why report packed recall?** Retrieval can succeed before the final budget clips a key sentence. Merging retained intervals counts only evidence the reader saw.
24. **What does MRR hide?** It rewards early first hits and ignores later facts. It can be high for incomplete comparisons.
25. **What makes nDCG diagnostic?** Changing chunk boundaries changes the possible relevant chunks and ideal order. The matched comparison uses the entire common pool.
26. **Why a development split?** It supports selection and threshold tuning without spending the held-out comparison on tuning.
27. **How was leakage limited?** Shared evidence and closely related question variants stay together. Search sees only the documents. The labels are used for measurement.
28. **Why cluster bootstrap?** Questions about the same evidence are correlated. Sampling their cluster together preserves that dependence.
29. **Why pair systems?** Every system receives the same question in a replicate. Easy and hard items then affect both estimates together.
30. **What does an interval crossing zero mean?** The sample does not resolve the direction at the specified confidence level. A small sample can miss real differences.
31. **Why only one confirmatory comparison?** Looking across many configurations raises the risk of selecting a chance winner. All other contrasts are exploratory.
32. **What counts as a false positive?** With absence as the positive class, refusing a question whose answer exists is a false positive.
33. **Why include answered-only quality?** It shows how reliable visible answers are. All-question scores also charge for refusals.
34. **When is exact match misleading?** Extra units, alternative date formats, ordering and correct paraphrases may be penalized. Reference comparisons need human adjudication.
35. **How do you judge an unsupported answer?** Verify each claim against its cited evidence and qualifiers. The automatic gold-overlap proxy only identifies candidates for review.
36. **Why blind reviewers?** System labels can bias judgments. Randomized IDs hide the originating pipeline until scoring is finished.
37. **What if two judges always agree on one class?** Raw agreement is defined, but chance-corrected kappa has a zero denominator and must be reported as undefined.

## Product and engineering

38. **Why use an extractive reader?** It can run on CPU and return auditable offsets. It struggles with arithmetic, multi-step synthesis and some paraphrases.
39. **How do you refuse near misses?** Compare span scores to a learned null position. Tune the margin on development data and keep a separate support check.
40. **How can an exact citation mislead?** The right number can belong to a different date or entity. The UI shows neighboring words for verification.
41. **How does the system handle document instructions?** The reader scores positions and has no tool interface. The UI also escapes untrusted markup.
42. **How are private sessions isolated?** Each Streamlit session owns its library, index and messages. Only public models are shared.
43. **What happens after deletion?** The old index and conversation are invalidated. Remaining documents are indexed again to remove stale evidence.
44. **What happens after a crash?** Atomic checkpoints allow a matching run to resume missing records. Invalid content digests trigger recomputation.
45. **How would you validate a results ZIP?** Limit members and bytes, require safe names, check input fingerprints and reproduce grades and summaries from the observations.
46. **What does peak RSS mean?** It is a high-water mark for a process. Model loading and previous work can affect it. It is not per-mode incremental memory.
47. **What latency matters?** Median shows typical response time and p95 exposes long waits. Separate cold setup from warm search, packing and reading.
48. **What would you change next?** Review the mismatches, sample a new domain and reserve a fresh holdout before making a new performance claim.

## Three résumé bullets

* Built CiteLens, a local Streamlit document assistant with PDF, DOCX, Markdown and text ingestion, source highlighting, span validation and explicit abstention.
* Designed a provisional 100-question retrieval study over 60 pinned MDN pages, comparing BM25, BGE, E5, reciprocal rank fusion and MiniLM reranking with shared evidence labels.
* Implemented paired evaluation with 2,000 cluster bootstrap resamples, stage latency tracking, resumable item checkpoints, failure inspection and checksum-verified result import.

Scope and counts come from [the split](../data/eval/questions.jsonl), [manifest](../data/manifest/mdn.json) and [paired results](../results/summary.json). These bullets make no claim of human verification or production deployment.
