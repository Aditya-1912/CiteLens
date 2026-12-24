"""Adversarial mutations of the public export, separate from fixture runs."""

import os
from pathlib import Path
import pytest
from citelens.settings import save, read
from citelens.artifacts import verify, seal, CORE

pytestmark = pytest.mark.skipif(
    not os.getenv("CITELENS_RESEARCH") or not Path("results/records.json").exists(),
    reason="Requires full public research export",
)


def test_public_mutations(tmp_path):
    from citelens.report import report

    for name in CORE:
        save(tmp_path / name, read(Path("results") / name))
    report(tmp_path)
    seal(tmp_path)
    verify(tmp_path)
    summary = read(tmp_path / "summary.json")
    summary["systems"]["bm25"]["R5"] = -1
    save(tmp_path / "summary.json", summary)
    with pytest.raises(ValueError, match="digest"):
        verify(tmp_path)
    seal(tmp_path)
    with pytest.raises(ValueError, match="Recomputation failed"):
        verify(tmp_path)
    rows = read(tmp_path / "records.json")
    rows[0] = rows[1]
    save(tmp_path / "records.json", rows)
    seal(tmp_path)
    with pytest.raises(ValueError, match="duplicate"):
        verify(tmp_path)
    run = read(tmp_path / "run.json")
    run["run_id"] = "other"
    save(tmp_path / "run.json", run)
    seal(tmp_path)
    with pytest.raises(ValueError, match="Incompatible"):
        verify(tmp_path)
