# CiteLens

Ask questions about private English documents. The Streamlit app highlights the words behind each answer and shows the file and physical page or section. Inference runs on your machine when you launch locally.

## Start

On Linux with Python 3.11 or 3.12 and venv installed, run one command in this folder.

```sh
./run.sh
```

Open the displayed Streamlit address. On the first run allow time for package downloads. The first search retrieves pinned public model assets. No API key or paid service is required. Run `make models` after setup to prefetch every model. Keep the server private. Scans may require local Tesseract English data. See [formats, limits and privacy](docs/ARCHITECTURE.md).

1. Drop a PDF, DOCX, TXT or Markdown file into Documents. Select the file to inspect extracted text. Removing or replacing it resets chat and the search index.
2. Ask one self-contained question. For a quick demo, save “The support desk opens at 09:00 on weekdays.” in a text file, then ask “When does the support desk open?”
3. Check the highlighted passage. Try “Who won the World Cup?” The expected refusal is **Question out of context.** With an empty library the app asks for a file.
4. Switch between Hybrid, Hybrid + reranking and Keywords. Evaluation and Failures show separate benchmark observations. They never search your uploads.

```mermaid
flowchart LR
  A[Session files] --> B[Parse and map offsets]
  B --> C[Chunks]
  C --> D[BM25]
  C --> E[E5 or BGE with FAISS]
  D --> F[Rank fusion]
  E --> F
  F --> G[Optional MiniLM reranking]
  G --> H[Pack cited evidence]
  D --> H
  H --> I[Local span reader]
  I --> J[Check scope and quotes]
  J --> K[Answer or refusal]
```

## Research

[Research report](docs/REPORT.md) · [Two-page summary](docs/CiteLens.pdf) · [Study plan](docs/EVALUATION_PLAN.md) · [Machine-readable scores](results/summary.json) · [Individual observations](results/records.json)

<!-- measured -->

On 56 answerable held-out questions, BM25 reached **93.8%** Recall@5, hybrid reached **97.3%**, and reranked hybrid reached **97.3%**. The paired reranked change from BM25 was **+3.6 percentage points** (95% cluster bootstrap interval +0.0 to +9.4, 2,000 valid resamples). Across all 70 questions, median retrieval took 2.0 ms for BM25 and 8,877.5 ms for reranked hybrid. All labels are provisional. The interval includes zero. The data do not establish an improvement. Normalized answer exact match was 8.9% with BM25 and 8.9% with reranking.

![CPU retrieval comparison](results/recall.svg)

<!-- measured -->

The app adds qualifier and weak-span checks tested separately on sample PDFs. The benchmark compares the same frozen span reader across search methods. It measures English MDN documents, with key/value header examples rather than complex tables. A quote can be real and still address the wrong fact. Scans, long multi-step questions, dates and conflicting policies require inspection.

## Reproduce or inspect

Run commands from the repository root. Make targets set PYTHONPATH. Direct module commands require `export PYTHONPATH=src` and an activated environment.

| Command | Purpose |
| --- | --- |
| `make setup` | Create .venv and install pinned direct runtime and development dependencies |
| `make test` | Offline tests without external model calls |
| `make fetch` | Fetch or hash-check the public corpus |
| `make models` | Fetch and hash-check four ONNX models |
| `make smoke` | Retrieve a real MDN passage without neural models |
| `make index` | Build the default benchmark index in RAM |
| `make integration` | Include tokenizer and live PDF checks |
| `make dev` | Run development selection and calibrate the reader |
| `make frozen` | Run or resume the paired test protocol and create the reports |
| `make verify` | Verify hashes and reconstruct rankings' evidence scores, grades and summaries |
| `make export` | Write .local/results.zip |
| `make import FILE=/path/to/results.zip` | Validate and store a separate copy in .local/imports |
| `make notebook` | Embed tracked, allowlisted source files in the notebook |
| `make backup` | Package the clean committed project, study and results plus a Git bundle |

For a pinned Linux Python 3.12 environment, install requirements-lock.txt in a fresh venv. For an unpublished experiment use a fresh checkout. The shipped results are already measured. Development and test commands write into results/. Repetition of this holdout is for reproduction only. The original run ID is in [run.json](results/run.json). To edit retrieval defaults see [the YAML](configs/default.yaml). Configuration is validated by Pydantic. For a non-benchmark query, put files in ignored data/raw and run the following.

```sh
source .venv/bin/activate
export PYTHONPATH=src
python -m citelens ask --raw --mode hybrid --size 256 "When does the support desk open?"
```

### Notebook and review

Upload [CiteLens_Complete.ipynb](notebooks/CiteLens_Complete.ipynb) into Colab. Choose a free CPU runtime with Python 3.11 or 3.12. Run all in smoke mode, then choose research for the full experiment. DRIVE enables optional persistence in your own Google Drive. The research profile uses quantized ONNX CPU inference, leaving CUDA and PyTorch untouched. The machine must have enough time for indexing, cross-encoding and reading. Running the notebook does not publish results.

* [Owner question review](data/eval/review.csv) and [blind answer review](results/review.csv) use [this rubric](docs/REVIEW.md).
* [Corpus attribution and model origins](docs/ATTRIBUTION.md) are paired with [the manifest](data/manifest/mdn.json) and [model checksums](configs/models.json).
* [Interview guide](docs/INTERVIEW.md), [recovery and GitHub instructions](docs/RECOVERY.md), [progress log](PROJECT_PROGRESS.md) and [continuation notes](RESUME_TASK.md).

## Optional local services

Both the app and API accept explicitly dated versions such as `manual--2024-01-01.pdf` and `manual--2025-03-01.pdf`. Ask “As of 2024-07-01, what is the travel allowance?” to select the latest filename date at or before that day per document family. Undated documents remain searchable. With no date, both versions can be retrieved. Inspect cited filenames and check conflicting evidence. A filename is an explicit convention, independent of the legal effective date in a document.

For private local use only, start the stateless FastAPI server in a separate terminal after setup.

```sh
.venv/bin/python -m pip install -r requirements-api.txt
PYTHONPATH=src .venv/bin/python -m uvicorn citelens.api:app --host 127.0.0.1 --port 8765 --no-access-log
```

```sh
curl http://127.0.0.1:8765/health
curl -H 'Content-Type: application/json' http://127.0.0.1:8765/ask -d '{"question":"Who is the project manager?","documents":[{"name":"notes.txt","text":"The project manager is Priya Singh."}],"mode":"bm25"}'
```

Supply text for Markdown or plain text, or base64_data for binary documents. The request can set as_of to an ISO date or structure to true for heading-aware passage boundaries. Use one API worker. Requests are limited to 16 MiB, 30 submissions a minute and one inference at a time. A 120-second response timeout leaves the worker reserved until outstanding computation finishes. Public downloads use up to three attempts. Logs include stage metadata and omit document and question content. There is no public authentication or multi-tenant service layer.

The optional container starts Streamlit on port 8501. It excludes uploads, checkpoints, environment files and model weights. First use still requires public downloads.

```sh
docker build -t citelens:dev .
docker run --rm -p 127.0.0.1:8501:8501 citelens:dev
```

The manual GitHub Actions workflow runs offline unit checks after installing dependencies. No remote workflow was triggered. Check free minutes before dispatching. The deterministic retrieval fixture in [recall-v1.json](tests/fixtures/recall-v1.json) has 40 synthetic cases, 2.5 percentage points of resolution and a gate at a drop greater than three points. Its baseline is fixed independently of the MDN study.
