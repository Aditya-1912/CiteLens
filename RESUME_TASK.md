# Continue CiteLens

Work on the [dev branch](https://github.com/Aditya-1912/CiteLens/tree/dev). Confirm repository visibility before pushing. Review the [build log](PROJECT_PROGRESS.md) and [recovery guide](docs/RECOVERY.md). Preserve existing history and keep raw uploads, weights, credentials, indexes and private working data outside Git.

From a clean checkout on Linux with Python 3.12, run `make restore`, then `./run.sh`. For a portable release, run `make backup` on a clean dev commit. See [operations](docs/OPERATIONS.md) for individual commands.

The frozen CPU study has finished with 210 retrieval observations and 140 reader outputs on 70 test questions. The owner still needs to review the 100 draft questions and complete the 30 blinded ratings using the [review guide](docs/REVIEW.md). No external judge ran. Colab replication is optional and remains pending.

The study fingerprints its measured source and inputs. The chat safeguards and dated version selection are separate from the measured reader. Run `make verify` to check the original study. Use a separate checkout for reproduction. Keep the original measurements and use a fresh holdout for any future tuning.
