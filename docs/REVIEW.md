# Owner review

No generated record has human approval. Work in a copy of [the question sheet](../data/eval/review.csv). The JSONL is frozen and changes invalidate checkpoints. Review the original Markdown, confirm the question has one defensible interpretation, check the reference and each required group, and add any alternative spans. For absent questions, search for paraphrases in all 60 pages. The assistant's substring checks are only a first pass. Mark each row verified, revise, or reject in your copy. Only the owner can approve. Publish corrections as a new version with fresh held-out questions for new claims.

For blind scoring open results/review.csv first. Keep review_key.json hidden until scoring ends. The sample cycles through available system and question-type strata with seed 1912. It intentionally overrepresents rare types. Use one row per blind ID. Consult the MDN sources and the question text. Enter 1 or 0 or leave blank if unjudgeable.

* Correct means all required facts are present with correct units, dates and scope. A refusal is correct only for an absent answer.
* Supported means every factual claim follows from its supplied quote with qualifiers intact. Leave blank for a refusal.
* Relevant means the answer directly addresses the question, or the refusal is appropriate.

Have the second judge score the same IDs independently. Run `PYTHONPATH=src python scripts/agreement.py owner.csv second.csv`. Report paired counts with raw agreement and Cohen's kappa. Undefined kappa is null. Do not turn unpaired ratings into agreement.

No independent local generative judge was configured. RAGAS faithfulness and relevance remain pending. An optional future judge environment should pin ragas==0.2.15 and record model hashes, judge prompts, failures, self-judging status and the actual sample. Do not send documents to a hosted evaluator. Neither token overlap nor valid citation IDs are measures of entailment.
