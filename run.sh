#!/bin/sh
set -eu
cd "$(dirname "$0")"
if [ ! -x .venv/bin/python ]; then python3 -m venv .venv; fi
if ! .venv/bin/python -c 'import streamlit,onnxruntime,rank_bm25,faiss,pymupdf,docx,tokenizers' 2>/dev/null; then
  .venv/bin/python -m pip install -r requirements.txt
fi
export PYTHONPATH=src
exec .venv/bin/python -m streamlit run app.py "$@"
