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
