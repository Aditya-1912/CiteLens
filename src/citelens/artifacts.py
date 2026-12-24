"""Strict, bounded exchange of public research results. Never extract executable content."""

from pathlib import Path
import zipfile
import tempfile
import stat
import math
from .settings import atomic, digest, read, save, config
from .experiment import signature, contexts
from .assets import corpus
from .report import report, MODES
from .evidence import questions, metrics
from .study import fingerprint
from .search import chunks, pack
from .quality import grade
from .answers import OUT

CORE = {"development.json", "freeze.json", "records.json", "run.json"}
DERIVED = {
    "summary.json",
    "summary.csv",
    "timing.csv",
    "failures.json",
    "review.csv",
    "review_key.json",
    "recall.svg",
    "provenance.json",
}
ALLOWED = CORE | DERIVED | {"sha256.json"}


def check_rows(root):
    dev = read(root / "development.json")
    frozen = read(root / "freeze.json")
    run = read(root / "run.json")
    if (
        dev["run"] != fingerprint()
        or frozen["key"] != signature()
        or run["run_id"] != digest(frozen)
        or frozen["selected"] != dev["selected"]
        or run["environment"]["models"] != read("configs/models.json")
    ):
        raise ValueError("Incompatible source, model or run")
    docs = corpus()
    qs = {q["id"]: q for q in questions(docs) if q["split"] == "test"}
    rows = read(root / "records.json")
    expected = {(key, m) for key in qs for m in MODES}
    if (
        len(rows) != len(expected)
        or {(r["id"], r["mode"]) for r in rows} != expected
        or run["ids"] != list(qs)
    ):
        raise ValueError("Incomplete or duplicate records")
    sel = frozen["selected"]
    policy = sel["policy"]
    if (
        policy not in ["128", "256", "512", "semantic"]
        or sel["count"] not in [3, 5, 8]
        or sel["dense"] not in ["bge", "e5"]
    ):
        raise ValueError("Unknown configuration")
    cfg = config(
        size=256 if policy == "semantic" else int(policy), passages=sel["count"]
    )
    pool = {
        (c.doc.name, c.start, c.end): c
        for c in chunks(docs, cfg, "semantic" if policy == "semantic" else "fixed")
    }
    for r in rows:
        q = qs[r["id"]]
        if (r["cluster"], r["answerable"]) != (q["cluster"], q["answerable"]):
            raise ValueError("Mismatched question")
        hits = [(pool[(n, a, b)], score) for n, a, b, score in r["ranking"]]
        if len({c.id for c, _ in hits}) != len(hits) or any(
            not math.isfinite(v) for c, v in hits
        ):
            raise ValueError("Invalid ranking")
        if any(v < 0 or not math.isfinite(v) for v in r["ms"].values()):
            raise ValueError("Invalid timing")
        cs, n = pack(hits, cfg)
        if (
            cs != contexts(docs, r)
            or n != r["tokens"]
            or r["metrics"]
            != metrics(q["groups"], [c for c, _ in hits], pool.values(), cs)
        ):
            raise ValueError("Mismatched evidence")
        if r["mode"] != "hybrid":
            a = r["answer"]
            text = " · ".join(c["text"] for c in a["claims"]) or OUT
            if a["text"] != text or r["grade"] != grade(q, a, cs):
                raise ValueError("Mismatched answer")


def seal(root):
    save(
        root / "sha256.json",
        {n: digest((root / n).read_bytes()) for n in sorted(CORE | DERIVED)},
    )


def verify(root=Path("results")):
    hashes = read(root / "sha256.json")
    if set(hashes) != CORE | DERIVED or any(
        digest((root / n).read_bytes()) != sha for n, sha in hashes.items()
    ):
        raise ValueError("Result digest mismatch")
    check_rows(root)
    with tempfile.TemporaryDirectory() as work:
        tmp = Path(work)
        atomic(tmp / "records.json", (root / "records.json").read_bytes())
        report(tmp)
        for name in DERIVED:
            if (tmp / name).read_bytes() != (root / name).read_bytes():
                raise ValueError(f"Recomputation failed for {name}")


def export(path, root=Path("results")):
    verify(root)
    path = Path(path)
    path.parent.mkdir(exist_ok=True, parents=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as f:
        with zipfile.ZipFile(f, "w", zipfile.ZIP_DEFLATED) as z:
            for n in sorted(ALLOWED):
                z.write(root / n, n)
    Path(f.name).replace(path)


def unpack(path, target):
    if Path(path).stat().st_size > 16 * 1024**2:
        raise ValueError("Oversize archive")
    with zipfile.ZipFile(path) as z:
        entries = z.infolist()
        if (
            len(entries) != len(ALLOWED)
            or {i.filename for i in entries} != ALLOWED
            or sum(i.file_size for i in entries) > 32 * 1024**2
        ):
            raise ValueError("Unsafe or incomplete archive")
        for i in entries:
            if (
                i.orig_filename != i.filename
                or stat.S_ISLNK(i.external_attr >> 16)
                or i.file_size > 12 * 1024**2
                or i.compress_type not in [0, 8]
            ):
                raise ValueError("Unsafe entry")
            atomic(target / i.filename, z.read(i))


def import_run(path, dest=Path(".local/imports")):
    dest.mkdir(exist_ok=True, parents=True)
    with tempfile.TemporaryDirectory(dir=dest) as folder:
        tmp = Path(folder)
        unpack(path, tmp)
        verify(tmp)
        target = dest / digest((tmp / "sha256.json").read_bytes())
        if target.exists():
            raise ValueError("Run already imported")
        tmp.rename(target)
        return target
