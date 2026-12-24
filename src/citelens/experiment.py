"""Calibrate a shared reader margin. Freeze it before the one held-out pass."""

from pathlib import Path
from .study import build, checkpoint, fingerprint, environment, rss, retrieve, warm
from .assets import corpus
from .settings import digest, read, save
from .evidence import questions
from .answers import Reader, decide, answer
from .search import Chunk
from .quality import grade, aggregate

ROOT = Path("results")


def setup(split):
    dev = read(ROOT / "development.json")
    if dev["run"] != fingerprint():
        raise ValueError("Development inputs changed. Use a new run.")
    docs = corpus()
    qs = [q for q in questions(docs) if q["split"] == split]
    return dev["selected"], docs, qs


def contexts(docs, row):
    by = {d.name: d for d in docs}
    return [Chunk(by[n], a, b) for n, a, b in row["packed"]]


def signature():
    return fingerprint(("answers", "quality", "experiment"))


def calibrate():
    sel, docs, qs = setup("dev")
    key = signature()
    inputs = []
    for q in qs:
        path = Path(".local") / fingerprint() / "rerank" / q["id"]
        row = read(path)["value"]
        if read(path)["digest"] != digest([fingerprint() + "rerank" + q["id"], row]):
            raise ValueError("Invalid checkpoint")
        cs = contexts(docs, row)
        candidates, total = checkpoint(
            Path(".local") / key / "cal" / q["id"],
            digest([key, q["question"], row["packed"]]),
            lambda: Reader().candidates(q["question"], cs),
        )
        inputs.append((q, cs, candidates, total))
    grid = {}
    for t in [-10, -8, -6, -4, -2, 0, 2, 4, 6, 8]:
        rows = []
        for q, cs, candidates, total in inputs:
            a = decide(q["question"], cs, candidates, t)
            a.update(input_tokens=total, output_tokens=0)
            rows.append(
                dict(answerable=q["answerable"], answer=a, grade=grade(q, a, cs))
            )
        grid[t] = aggregate(rows)
    # Balanced accuracy, then fewer missed valid questions, then greater margin.
    threshold = max(
        grid,
        key=lambda t: (grid[t]["coverage"] + grid[t]["recall"], grid[t]["coverage"], t),
    )
    out = dict(
        key=key,
        selected=sel,
        threshold=threshold,
        grid=grid,
        pilot="dev 256 rerank top five",
    )
    save(ROOT / "freeze.json", out)
    print("Frozen", sel, threshold, flush=True)


def evaluate():
    frozen = read(ROOT / "freeze.json")
    sel, docs, qs = setup("test")
    if frozen["key"] != signature() or frozen["selected"] != sel:
        raise ValueError("New calibration required")
    key = digest(frozen)
    base = Path(".local") / key
    load = warm()
    db, info = build(docs, sel["policy"], sel["dense"])
    rows = []
    modes = ["bm25", "hybrid", "rerank"]
    for i, q in enumerate(qs):

        def one(mode):
            row = retrieve(db, q, mode, sel["count"])
            row.update(mode=mode, cluster=q["cluster"], answerable=q["answerable"])
            if mode != "hybrid":
                cs = contexts(docs, row)
                a = answer(q["question"], cs, frozen["threshold"])
                row.update(answer=a, grade=grade(q, a, cs))
                row["ms"]["reader"] = a["reader_ms"]
                row["ms"]["end_to_end"] = (
                    a["reader_ms"] + row["ms"]["pack"] + row["ms"]["retrieval"]
                )
            return row

        for mode in modes[i % 3 :] + modes[: i % 3]:
            rows.append(
                checkpoint(
                    base / mode / q["id"], key + mode + q["id"], lambda: one(mode)
                )
            )
        print(i + 1, "of", len(qs), flush=True)
    save(ROOT / "records.json", rows)
    save(
        ROOT / "run.json",
        dict(
            run_id=key,
            build=info,
            peak_mib=rss(),
            cold_load_s=load,
            environment=environment(),
            ids=[q["id"] for q in qs],
            failures=0,
            prompt="SQuAD2 paired question and passage, no instructions",
            decoding="max logit span up to 40 tokens or null, fixed QA window 384",
        ),
    )
