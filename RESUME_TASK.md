Work on dev only. Read PROJECT_PROGRESS.md before resuming. Never publish until the destination is verified private and writable. Leave reviews to the owner.

Use python -m citelens.study then citelens.experiment.calibrate for a new development run. Never tune against held-out output. Identical runs resume from .local, keep it private.

The original measured retrieval code is fingerprinted. Client-only support checks are in chat.py. The final artifacts are rebuilt with python -m citelens report followed by make verify. Do not run make frozen over an existing report to refresh timings.
