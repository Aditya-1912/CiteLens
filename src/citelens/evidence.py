import json, math
from pathlib import Path
import numpy as np


def questions(docs=None):
    rows = [
        json.loads(s)
        for s in Path("data/eval/questions.jsonl").read_text().splitlines()
    ]
    validate(rows, docs)
    return rows


def validate(rows, docs=None):
    versions = {d.name: d for d in docs or []}
    seen = set()
    splits = {}
    for r in rows:
        for key in (r["id"], r["question"].lower().strip()):
            if key in seen:
                raise ValueError("Duplicate question")
            seen.add(key)
        if bool(r["groups"]) != r["answerable"] or (
            not r["answerable"] and not r["absence"]
        ):
            raise ValueError("Ambiguous evidence")
        keys = [r["cluster"]]
        for g in r["groups"]:
            if not g:
                raise ValueError("Empty group")
            for s in g:
                keys.append(s["version"])
                if docs:
                    d = versions[s["doc"]]
                    a, b = s["start"], s["end"]
                    if not (
                        0 <= a < b <= len(d.text)
                        and d.version == s["version"]
                        and d.text[a:b] == s["quote"]
                        and d.location(a, b) == s["section"]
                    ):
                        raise ValueError("Stale evidence")
        for key in keys:
            if splits.setdefault(key, r["split"]) != r["split"]:
                raise ValueError("Split leakage")


def covered(cs, s):
    a, b = s["start"], s["end"]
    last = a
    total = 0
    for c in sorted(cs, key=lambda c: c.start):
        if c.doc.version == s["version"] and c.doc.name == s["doc"]:
            total += max(0, min(b, c.end) - max(last, c.start))
            last = max(last, c.end)
    return 2 * total >= b - a


def packed_recall(groups, cs):
    return sum(any(covered(cs, s) for s in g) for g in groups) / len(groups)


def metrics(groups, cs, pool, packed):
    if not groups:
        return {}

    def hits(c):
        return {i for i, g in enumerate(groups) if any(covered([c], s) for s in g)}

    labels = [hits(c) for c in cs]
    out = {f"R{k}": len(set().union(*labels[:k])) / len(groups) for k in (1, 3, 5, 10)}
    out["all5"] = int(out["R5"] == 1)
    out["MRR"] = next((1 / i for i, h in enumerate(labels, 1) if h), 0)
    gain = lambda i: 1 / math.log2(i + 2)
    ideal = sum(gain(i) for i in range(min(10, sum(bool(hits(c)) for c in pool))))
    out["nDCG10"] = (
        sum(gain(i) for i, h in enumerate(labels[:10]) if h) / ideal if ideal else 0
    )
    out["packed"] = packed_recall(groups, packed)
    return out


def bootstrap(pairs, seed=1912):
    by = {}
    for cluster, x, y in pairs:
        by.setdefault(cluster, []).append((x, y))
    sums = np.array([np.sum(v, axis=0) for v in by.values()])
    counts = np.array([len(v) for v in by.values()])
    idx = np.random.default_rng(seed).integers(len(by), size=(2000, len(by)))
    a, b = (sums[idx].sum(1) / counts[idx].sum(1)[:, None]).T
    means = sums.sum(0) / counts.sum()
    return {
        key: dict(
            mean=float(m), ci=np.percentile(v, [2.5, 97.5]).tolist(), valid=len(v)
        )
        for key, m, v in zip(
            ["base", "other", "delta"], [*means, means[1] - means[0]], [a, b, b - a]
        )
    }
