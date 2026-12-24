# Recover CiteLens

The private [dev branch](https://github.com/Aditya-1912/CiteLens/tree/dev) contains the source, Streamlit pages, sample PDF, dependency pins, configuration, tests, benchmark labels, saved measurements, notebook, reports and backup tools. A fresh checkout can verify the published experiment without repeating the held-out run.

## Replace one missing file

Run these commands from your existing checkout. Check the branch and any local edits first. Restore only the path you intend to replace. The last command overwrites the working copy of that file.

```sh
git status --short --branch
git fetch origin dev
git diff HEAD origin/dev -- README.md
git restore --source=origin/dev --worktree -- README.md
```

Substitute a path such as `src/citelens/chat.py` for `README.md`. To restore a file deleted locally from the current commit without a network connection, use `git restore --source=HEAD --worktree -- README.md`. For a file also removed from the branch, find its last good revision with `git log --all -- README.md` and specify that commit as the source.

## Rebuild from GitHub

Use a new directory on Linux with Git, GNU Make, Python 3.12 and its venv module. You need GitHub access to the private repository and network access for the initial downloads. On Ubuntu 24.04 the system packages are `git make python3.12 python3.12-venv`. For scanned PDFs, install `tesseract-ocr` and `tesseract-ocr-eng` as well.

```sh
git clone --branch dev https://github.com/Aditya-1912/CiteLens.git CiteLens-restored
cd CiteLens-restored
git fsck --full
make restore PYTHON=python3.12
./run.sh
```

The restore target creates `.venv`, installs [locked packages](../requirements-lock.txt) with uv if available or pip otherwise, checks dependencies and creates `data/raw/`. It fetches the public documents and four model sets, verifies their hashes, validates the saved study and runs the full test suite, including the API and live PDF checks. It leaves the recorded results intact. Start with [the example questions](../README.md#try-it-with-a-two-page-pdf) to confirm that the UI works.

### What lives outside Git

| Missing item | Recovery |
| --- | --- |
| Python packages or entire environment | Run `make restore` in a fresh checkout. Keep prior environments separate. |
| Public MDN corpus in `data/benchmark/` | Run `make fetch` after installing dependencies. URLs and hashes are in the [corpus manifest](../data/manifest/mdn.json). |
| Weights and tokenizers in `.models/` | Run `make models` using the [model manifest](../configs/models.json). |
| Search index and chat session | Upload the originals again to rebuild the index. Chat history is temporary. |
| Personal documents, local credentials, uncommitted edits or pending review work | Recover from your own secure backup. Git cannot reconstruct files it never received. |
| Interrupted research checkpoints in `.local/` | A matching local checkpoint can resume an interrupted run. Published observations are tracked separately in [results](../results). |

If an asset fails its checksum, inspect the failed file and move it aside before retrying. Keep the expected digest unchanged. A new installation depends on the pinned public files remaining available. For offline use, retain a working installation and a secure local copy of permitted assets. Keep uploads, credentials and model files out of Git and release archives.

## Create a portable backup

From a clean, restored `dev` checkout run `make backup`. It creates a sibling directory named `CiteLens-<short-commit>`. Store a copy of that directory on a separate trusted device. Keep the checksums with it.

| File | Contents |
| --- | --- |
| `CiteLens.bundle` | Git history reachable from dev |
| `CiteLens.zip` | All tracked files at the release commit |
| `study.zip` | Research documents, results, review sheets, manifests and notebook |
| `results.zip` | Validated results for the CiteLens importer |
| `SHA256SUMS` | Digests of all four files |

### Recover with a bundle

From the backup directory, verify the files and clone into a new folder.

```sh
sha256sum -c SHA256SUMS
git clone --branch dev CiteLens.bundle CiteLens-restored
cd CiteLens-restored
git fsck --full
make restore PYTHON=python3.12
./run.sh
```

A bundle clone uses the local bundle as its origin. To reconnect to GitHub later, run `git remote rename origin backup`, then `git remote add origin https://github.com/Aditya-1912/CiteLens.git` and `git fetch origin dev`. Inspect any differences before integrating changes.

Alternatively, unpack `CiteLens.zip`, enter `CiteLens/`, run `make restore` and start with `sh run.sh`. Use the bundle when you need history or Git-based packaging.

### Check a results archive

Run `make import FILE=/absolute/path/to/results.zip` in a restored checkout. The importer validates expected paths, byte limits, source identity, checksums, evidence and summary consistency. It stores the validated copy under `.local/imports/` without replacing tracked results. Only import archives from a trusted source. Integrity checks alone cannot establish authorship.
