"""Package only reviewed Git objects plus allowlisted, verified result files."""

from pathlib import Path
import hashlib
import subprocess
import zipfile
import sys
from citelens.artifacts import export


def git(*args):
    return subprocess.check_output(["git", *args])


def main():
    if git("status", "--porcelain").strip():
        sys.exit("Commit reviewed files before making a backup.")
    sha = git("rev-parse", "--short", "HEAD").decode().strip()
    target = Path("..").resolve() / ("CiteLens-" + sha)
    target.mkdir(exist_ok=True)
    git(
        "archive",
        "--format=zip",
        "--prefix=CiteLens/",
        "-o",
        str(target / "CiteLens.zip"),
        "HEAD",
    )
    git(
        "archive",
        "--format=zip",
        "-o",
        str(target / "study.zip"),
        "HEAD",
        "docs",
        "results",
        "data/eval",
        "data/manifest",
        "README.md",
        "notebooks",
    )
    git("bundle", "create", str(target / "CiteLens.bundle"), "dev")
    git("bundle", "verify", str(target / "CiteLens.bundle"))
    export(target / "results.zip")
    for p in target.glob("*.zip"):
        with zipfile.ZipFile(p) as z:
            if z.testzip() is not None:
                raise ValueError("Damaged archive")
    lines = [
        hashlib.sha256(p.read_bytes()).hexdigest() + "  " + p.name
        for p in sorted(target.iterdir())
        if p.suffix in (".bundle", ".zip")
    ]
    (target / "SHA256SUMS").write_text("\n".join(lines) + "\n")
    print(target)


if __name__ == "__main__":
    main()
