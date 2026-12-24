# Recovery and delivery

Use Python 3.11 or 3.12 on Linux. The local package uses POSIX resource accounting. If the network is unavailable, an existing installation with verified public assets can work offline. Never substitute unverified assets. Move a file with a digest error aside for inspection, then run make fetch or make models. Checkpoints in .local are disposable private working data. A checksum over source, model manifest, corpus manifest, questions, plan, settings and checkpoint contents protects each observation. Changing a relevant input starts another run. Preserve all old results outside the tree before starting a new experiment. Do not rerun test to tune a setting.

From the directory holding the downloads, check the archives and recover Git history with these commands.

```sh
sha256sum -c SHA256SUMS
git clone -b dev CiteLens.bundle restored
cd restored
git fsck --full
make setup
make test
make verify
./run.sh
```

The source ZIP is an alternative to the bundle. The study ZIP contains the docs, results, review files and notebook. The standalone results ZIP can be validated by running `make import FILE=/path/to/results.zip` once. It goes to .local/imports under its checksum without overwriting tracked research. The importer rejects unexpected paths, links, duplicates, oversized payloads, incompatible sources, broken checksums, invalid packed contexts and inconsistent summaries. It cannot establish who produced a self-consistent archive. Use only trusted sources.

## Private GitHub handoff

The intended remote is https://github.com/Aditya-1912/CiteLens.git. Verify the owner and connector permission. These commands assume an authenticated GitHub CLI with access. Stop if verification fails. Use the restored local dev branch. This sequence publishes one time only to a verified empty repository. For a populated remote inspect all branches and history, first integrate changes locally on top of its existing dev or default branch and retest. Never replace its history.

```sh
set -eu
test "$(git branch --show-current)" = dev
test -z "$(git status --porcelain)"
test "$(gh api repos/Aditya-1912/CiteLens --jq '[.full_name,.private,.permissions.push] | @tsv')" = "$(printf 'Aditya-1912/CiteLens\\ttrue\\ttrue')"
remote=https://github.com/Aditya-1912/CiteLens.git
refs=$(git ls-remote "$remote")
printf '%s\\n' "$refs"
test -z "$refs"
{ git remote get-url origin >/dev/null 2>&1 && git remote rename origin bundle; } || true
git remote add origin "$remote"
git push -u origin HEAD:refs/heads/dev
git clone -b dev "$remote" ../check-citelens
test "$(git rev-parse HEAD)" = "$(git -C ../check-citelens rev-parse HEAD)"
git -C ../check-citelens fsck --full
```

Make backups after each reviewed local release with `make backup`. This writes only allowlisted research files and tracked Git history to a sibling directory keyed by commit.
