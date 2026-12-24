# Continue CiteLens

The frozen study has finished. There are 210 saved retrieval observations for 70 held-out questions, plus 140 paired reader observations. The 100 questions and 30 blind ratings still need owner review. See docs/REVIEW.md. No external judge ran. The Colab notebook supports optional replication. Do not tune against these held-out outcomes or overwrite this report to refresh timing.

Work on dev only. Read PROJECT_PROGRESS.md and docs/RECOVERY.md. Check the exact private GitHub target Aditya-1912/CiteLens and inspect all refs before publishing. Both Git and the connector returned repository-not-found on the latest access checks. Publish once to dev when verified. Do not touch main or force a push.

To verify locally, run make setup, install requirements-api.txt for optional tests, then run make verify and CITELENS_MODELS=1 CITELENS_RESEARCH=1 make test. To run the interactive application, use ./run.sh. Build the portable archives with make backup from a clean release commit. Keep uploads, models and .local outside source control.

The original measured retrieval and reader code is fingerprinted. The interactive support checks in chat.py and dated version selection are separate. Rebuild derived tables only with python -m citelens report, then run make verify. An interrupted reproduction resumes its matching records from .local. Never supply a cache from another experiment.
