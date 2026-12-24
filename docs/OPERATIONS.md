# Running CiteLens

Run commands from the repository root. Make targets set PYTHONPATH. Direct module commands require `export PYTHONPATH=src` and an activated environment.

| Command | Purpose |
| --- | --- |
| `make restore` | Build the locked Python 3.12 environment, fetch assets, verify results and run the full suite |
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

For a pinned Linux Python 3.12 environment, install requirements-lock.txt in a fresh venv. For an unpublished experiment use a fresh checkout. The shipped results are already measured. Development and test commands write into results/. Repetition of this holdout is for reproduction only. The original run ID is in [run.json](../results/run.json). To edit retrieval defaults see [the YAML](../configs/default.yaml). Configuration is validated by Pydantic. For a non-benchmark query, put files in ignored data/raw and run the following.

```sh
source .venv/bin/activate
export PYTHONPATH=src
python -m citelens ask --raw --mode hybrid --size 256 "When does the support desk open?"
```

## Notebook and review

Upload [CiteLens_Complete.ipynb](../notebooks/CiteLens_Complete.ipynb) into Colab. Choose a free CPU runtime with Python 3.11 or 3.12. Run all in smoke mode, then choose research for the full experiment. DRIVE enables optional persistence in your own Google Drive. The research profile uses quantized ONNX CPU inference, leaving CUDA and PyTorch untouched. The machine must have enough time for indexing, cross-encoding and reading. Running the notebook does not publish results.

* [Owner question review](../data/eval/review.csv) and [blind answer review](../results/review.csv) use [this rubric](REVIEW.md).
* [Corpus attribution and model origins](ATTRIBUTION.md) are paired with [the manifest](../data/manifest/mdn.json) and [model checksums](../configs/models.json).
* [Interview guide](INTERVIEW.md), [recovery and GitHub instructions](RECOVERY.md), [progress log](../PROJECT_PROGRESS.md) and [continuation notes](../RESUME_TASK.md).

## Versioned documents

Both the app and API accept explicitly dated versions such as `manual--2024-01-01.pdf` and `manual--2025-03-01.pdf`. Ask “As of 2024-07-01, what is the travel allowance?” to select the latest filename date at or before that day per document family. Undated documents remain searchable. With no date, both versions can be retrieved. Inspect cited filenames and check conflicting evidence. A filename is an explicit convention, independent of the legal effective date in a document.

## Local API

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

## Docker

The optional container starts Streamlit on port 8501. It excludes uploads, checkpoints, environment files and model weights. First use still requires public downloads.

```sh
docker build -t citelens:dev .
docker run --rm -p 127.0.0.1:8501:8501 citelens:dev
```

## Continuous integration

The manual GitHub Actions workflow runs offline unit checks after installing dependencies. Check free minutes before dispatching. The deterministic retrieval fixture in [recall-v1.json](../tests/fixtures/recall-v1.json) has 40 synthetic cases, 2.5 percentage points of resolution and a gate at a drop greater than three points. Its baseline is fixed independently of the MDN study.
