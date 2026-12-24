"""Rebuild all report tables from paired, public benchmark observations."""

import csv
import io
import random
import json
from pathlib import Path
from .evidence import questions, bootstrap
from .quality import aggregate
from .settings import read, save, atomic, digest
from .study import summary

MODES = ("bm25", "hybrid", "rerank")
ROOT = Path("results")


def analyze(rows):
    by = {k: [r for r in rows if r["mode"] == k] for k in MODES}
    totals = {}
    for mode, group in by.items():
        totals[mode] = summary(group)
        if mode != "hybrid":
            totals[mode].update(aggregate(group))
    intervals = {}
    for left, right in (("bm25", "rerank"), ("bm25", "hybrid"), ("hybrid", "rerank")):
        matched = {r["id"]: r for r in by[right]}
        pairs = [(r, matched[r["id"]]) for r in by[left] if r["answerable"]]
        results = {}
        for m in list(pairs[0][0]["metrics"]) + (
            ["em", "f1"] if "hybrid" not in (left, right) else []
        ):
            key = "grade" if m in ("em", "f1") else "metrics"
            results[m] = bootstrap(
                [(a["cluster"], a[key][m], b[key][m]) for a, b in pairs]
            )
        intervals[right + "-" + left] = results
    return dict(systems=totals, intervals=intervals)


def issues(r):
    labels = []
    if r["metrics"].get("R5", 1) < 1:
        labels.append("Missing evidence")
    if r["metrics"].get("packed", 1) < 1:
        labels.append("Incomplete context")
    if "answer" in r:
        if r["answer"]["abstained"] and r["answerable"]:
            labels.append("False refusal")
        elif not r["answer"]["abstained"]:
            if not r["answerable"]:
                labels.append("False answer")
            elif not r["grade"]["em"]:
                labels.append("Reference mismatch")
            if r["grade"]["supported"] < r["grade"]["claims"]:
                labels.append("Support needs review")
    return labels


def csvdata(rows):
    buf = io.StringIO()
    writer = csv.DictWriter(
        buf, fieldnames=list(dict.fromkeys(k for r in rows for k in r))
    )
    writer.writeheader()
    for r in rows:
        writer.writerow(
            {
                k: (
                    "'" + v
                    if isinstance(v, str) and v.startswith(("=", "+", "-", "@"))
                    else v
                )
                for k, v in r.items()
            }
        )
    return buf.getvalue()


def blind(rows, qs):
    rng = random.Random(1912)
    strata = {}
    for r in rows:
        if "answer" in r:
            strata.setdefault((r["mode"], qs[r["id"]]["type"]), []).append(r)
    for pool in strata.values():
        rng.shuffle(pool)
    sample = []
    while len(sample) < 30:
        for pool in strata.values():
            if pool and len(sample) < 30:
                sample.append(pool.pop())
    rng.shuffle(sample)
    key = {}
    review = []
    for i, r in enumerate(sample, 1):
        uid = f"B{i:02}"
        key[uid] = [r["id"], r["mode"]]
        review.append(
            dict(
                blind_id=uid,
                question=qs[r["id"]]["question"],
                response=r["answer"]["text"],
                quotes=" | ".join(c["quote"] for c in r["answer"]["claims"]),
                correct="",
                supported="",
                relevant="",
                notes="",
            )
        )
    return review, key


def chart(totals):
    svg = [
        '<svg xmlns="http://www.w3.org/2000/svg" width="760" height="272" viewBox="0 0 760 272"><rect width="760" height="272" rx="12" fill="#f2f7f6"/><g font-family="sans-serif" fill="#163944"><text x="25" y="38" font-size="19" font-weight="bold">Evidence Recall@5</text><text x="585" y="38">Retrieval p50</text>'
    ]
    for i, (mode, title) in enumerate(
        zip(MODES, ["BM25", "Hybrid", "Reranked hybrid"])
    ):
        v = totals[mode]
        y = 83 + 60 * i
        w = 340 * v["R5"]
        svg.append(
            f'<text x="25" y="{y}">{title}</text><rect x="182" y="{y - 18}" height="22" width="340" fill="#d8e7e6"/><rect x="182" y="{y - 18}" height="22" width="{w}" fill="#087e72"/><text x="530" y="{y}">{v["R5"]:.1%}</text><text x="614" y="{y}">{v["retrieval_ms"][0]:,.1f} ms</text>'
        )
    svg.append(
        '<text x="25" y="250" font-size="13">Provisional · 56 answerable questions for recall · all 70 questions for timing · CPU</text></g></svg>'
    )
    return "".join(svg)


def report(root=ROOT):
    rows = read(root / "records.json")
    stats = analyze(rows)
    qs = {q["id"]: q for q in questions()}
    review, key = blind(rows, qs)
    save(root / "summary.json", stats)
    save(
        root / "failures.json",
        [dict(id=r["id"], mode=r["mode"], issues=issues(r)) for r in rows if issues(r)],
    )
    atomic(root / "review.csv", csvdata(review))
    save(root / "review_key.json", key)
    atomic(
        root / "summary.csv",
        csvdata([dict(mode=k, **v) for k, v in stats["systems"].items()]),
    )
    atomic(
        root / "timing.csv",
        csvdata([dict(id=r["id"], mode=r["mode"], **r["ms"]) for r in rows]),
    )
    atomic(root / "recall.svg", chart(stats["systems"]))
    save(
        root / "provenance.json",
        dict(
            corpus=read("data/manifest/mdn.json"),
            questions=digest(Path("data/eval/questions.jsonl").read_bytes()),
            splits={k: q["split"] for k, q in qs.items()},
            reviewed=sum(q["review"] == "verified" for q in qs.values()),
            license="MDN contributors CC BY-SA 2.5, normalized and excerpted. Code examples subject to linked MDN license.",
        ),
    )
    return stats


def review_csv():
    rows = [
        dict(
            id=r["id"],
            split=r["split"],
            question=r["question"],
            reference=r["reference"],
            evidence=json.dumps(r["groups"], ensure_ascii=False),
            absent=r["absence"],
            review=r["review"],
            notes="",
        )
        for r in questions()
    ]
    atomic("data/eval/review.csv", csvdata(rows))
