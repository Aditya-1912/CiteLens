# CiteLens

**Ask a question. Check the passage behind the answer.**

CiteLens searches your PDF, DOCX, TXT and Markdown files on your machine. It extracts a short answer from the text and highlights it alongside the filename and page or section. You can open the document in the sidebar to read the surrounding text.

[Quick start](#quick-start) · [Sample PDF](examples/library.pdf) · [Restore a checkout](docs/RECOVERY.md) · [Research report](docs/REPORT.md) · [Two-page summary](docs/CiteLens.pdf)

![CiteLens answering a question about the library director with a highlighted passage on page 2, then declining an unrelated question](docs/images/document-chat.png)

## Quick start

Use Linux, Git and Python 3.11 or 3.12 with `venv`. If GitHub requests authentication, sign in with an account that has read access.

```sh
git clone --branch dev https://github.com/Aditya-1912/CiteLens.git
cd CiteLens
./run.sh
```

Open [localhost:8501](http://localhost:8501) or the address printed by Streamlit. The launcher creates a virtual environment on first use. The first search downloads the required models from Hugging Face and verifies their checksums. CPU inference works without an API key or GPU.

**Restoring the entire project?** From a fresh checkout, use Python 3.12 and GNU Make. Run `make restore` to install the locked dependencies, download the public corpus and models, verify the saved results and run the full test suite. Then start the app with `./run.sh`. The [recovery guide](docs/RECOVERY.md) also covers individual files and Git bundles.

**Verified on [`d3f6f39`](https://github.com/Aditya-1912/CiteLens/commit/d3f6f394deb480e972d7467638345b7e08552715)** — All 28 tests passed in a fresh GitHub checkout on Linux with Python 3.12. Streamlit passed its startup health check. [Verification details](PROJECT_PROGRESS.md)

## Try it with a two-page PDF

Drag [examples/library.pdf](examples/library.pdf) into **Documents**. Wait for processing to finish, leave **Hybrid** selected and try these questions one at a time.

| Question | Expected response | Evidence |
| --- | --- | --- |
| Who is the library director? | Maya Patel | Page 2 |
| How many books can I borrow? | Up to seven books | Page 1 |
| When does the library close? | Question out of context. | The document gives only opening hours |
| Who won the World Cup? | Question out of context. | Unrelated to the document |

Select a filename to inspect the extracted text or use the trash icon to remove it. Changing the document collection clears the chat and rebuilds the search index. An empty collection prompts you to upload a document first.

**Evaluation** and **Failures** show results from a separate public benchmark. Your uploads stay out of that study.

## How it works

```mermaid
flowchart TD
    A[Session documents] --> B[Extract text and retain source locations]
    B --> C[Split into passages]
    C --> D[BM25 keyword search]
    C --> E[Dense search with FAISS]
    D --> F[Reciprocal rank fusion]
    E --> F
    F --> G[Optional MiniLM reranking]
    G --> H[Select evidence]
    D -->|Keywords mode| H
    H --> I[Extract an answer and check its source]
    I --> J[Highlighted citation or refusal]
```

**Hybrid** combines keyword and semantic search. **Hybrid + reranking** scores the leading candidates again with a cross-encoder. **Keywords** uses lexical retrieval alone. All three modes use a local extractive reader. Ask self-contained questions, since earlier chat turns are excluded from retrieval.

### Privacy and limits

- Run the server on a trusted machine. The browser sends files to that server. Parsing and inference run there, and the app has no external answer service or built-in public authentication.
- A session accepts up to 20 files, 12 MiB per file and 200 pages per PDF. Scanned pages may require local English Tesseract data. Check extraction warnings, especially for tables and complex layouts.
- A highlight confirms where the words appeared. The reader can still select the wrong fact or miss a qualifier. Verify important answers against the original document.

See [architecture and safeguards](docs/ARCHITECTURE.md) for session handling, model behavior and parser limits.

## Benchmark results

The CPU study used [60 English MDN pages](data/manifest/mdn.json) on HTTP status codes and [100 provisional questions](data/eval/questions.jsonl). We used 30 questions for development and held out 70 for testing. Recall measures the fraction of labeled evidence retrieved, averaged over the 56 answerable test questions. Median retrieval time covers all 70 and excludes answer extraction.

<!-- measured -->

| Retrieval method | Recall@1 | Recall@5 | Median retrieval | Answer exact match |
| --- | ---: | ---: | ---: | ---: |
| BM25 | 66.1% | 93.8% | 2.0 ms | 8.9% |
| Hybrid | 68.8% | 97.3% | 22.1 ms | Retrieval only |
| Hybrid + reranking | 83.9% | 97.3% | 8,877.5 ms | 8.9% |

Reranking changed Recall@5 by **+3.6 percentage points** compared with BM25. The 95% paired cluster bootstrap interval was +0.0 to +9.4 points (2,000 resamples). The interval includes zero, so a gain remains uncertain.

Answer quality was the main limitation. Exact match uses normalized answers on 56 questions. Of the 14 questions without supporting evidence, the reader answered 7 with BM25 and 7 with reranking when it should have declined.

<!-- measured -->

The live app uses shorter passages and additional checks for unsupported answers. The study evaluated a fixed reader with 512-token passages. Its scores describe this benchmark only. Owner review of the labels, blinded answer review and independent Colab replication remain pending.

[Study plan](docs/EVALUATION_PLAN.md) · [Scores and intervals](results/summary.json) · [Per-question records](results/records.json) · [Failure cases](results/failures.json) · [Review instructions](docs/REVIEW.md)

## Project guide

| Goal | Start here |
| --- | --- |
| Run tests, use the CLI, serve the FastAPI endpoints or build with Docker | [Operating guide](docs/OPERATIONS.md) |
| Inspect the implementation | [Streamlit entry point](app.py) · [Python package](src/citelens) · [Settings](configs/default.yaml) · [Tests](tests) |
| Reproduce the experiment | [Portable notebook](notebooks/CiteLens_Complete.ipynb) · [Run metadata](results/run.json) · [Research report](docs/REPORT.md) |
| Check data and model provenance | [Attribution and licenses](docs/ATTRIBUTION.md) · [Pinned model revisions](configs/models.json) |
| Back up or recover a release | [Recovery guide](docs/RECOVERY.md) · [Locked dependencies](requirements-lock.txt) · [Backup script](scripts/backup.py) |
