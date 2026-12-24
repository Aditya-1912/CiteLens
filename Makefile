PYTHON ?= python3
export PYTHONPATH := src
export OPENBLAS_NUM_THREADS := 1
export OMP_NUM_THREADS := 2
PY := .venv/bin/python
CLI := $(PY) -m citelens
.PHONY: setup app test integration fetch models index dev frozen smoke export verify import backup notebook
setup:
	$(PYTHON) -m venv .venv
	$(PY) -m pip install -r requirements-dev.txt
app:
	$(PY) -m streamlit run app.py
test:
	$(PY) -m pytest -q
integration:
	CITELENS_MODELS=1 $(PY) -m pytest -q
fetch models index dev smoke export verify:
	$(CLI) $@
frozen:
	$(CLI) test
import:
	$(CLI) import "$(FILE)"
backup:
	$(PY) scripts/backup.py
notebook:
	$(PY) scripts/notebook.py

# Recreate all runtime, research, test and API dependencies in the project venv.
.PHONY: restore
restore:
	$(PYTHON) -c 'import sys; assert sys.version_info[:2] == (3, 12), "Use Python 3.12 for the locked environment"'
	$(PYTHON) -m venv .venv
	@if command -v uv >/dev/null 2>&1; then \
		uv pip install --python $(PY) -r requirements-lock.txt; \
	else \
		$(PY) -m pip install -r requirements-lock.txt; \
	fi
	$(PY) -m pip check
	mkdir -p data/raw
	$(CLI) fetch
	$(CLI) models
	$(CLI) verify
	CITELENS_MODELS=1 CITELENS_RESEARCH=1 $(PY) -m pytest -q
