from pathlib import Path
import resource, sys, subprocess, platform, importlib.metadata, os
from time import perf_counter
import numpy as np
import faiss
from .assets import corpus
from .settings import config, digest, read, save
from .search import chunks, pack, Index
from .models import model, encode, prefix
from .evidence import questions, metrics


def fingerprint(extra=()):
    paths = [
        "configs/default.yaml",
        "configs/models.json",
        "data/manifest/mdn.json",
        "data/eval/questions.jsonl",
        "requirements.txt",
        "docs/EVALUATION_PLAN.md",
    ]
    return digest(
        {
            str(p): digest(Path(p).read_bytes())
            for p in paths
            + [
                f"src/citelens/{m}.py"
                for m in (
                    "settings",
                    "assets",
                    "documents",
                    "models",
                    "search",
                    "evidence",
                    "study",
                    *extra,
                )
            ]
        }
    )


def environment():
    rev = subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True)
    return dict(
        revision=rev.stdout.strip() or "snapshot",
        python=sys.version,
        system=platform.platform(),
        cpu=platform.processor() or platform.machine(),
        cores=os.cpu_count(),
        versions={
            s.split("==")[0]: importlib.metadata.version(s.split("==")[0])
            for s in Path("requirements.txt").read_text().splitlines()
        },
        concurrency=1,
        device="CPU",
        cache="uncached inference",
        settings=config().model_dump(),
        models=read("configs/models.json"),
    )


def rss():
    return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024


def summary(rows):
    out = {"n": len(rows), "answerable": sum(bool(r["metrics"]) for r in rows)}
    for key in sorted({k for r in rows for k in r["metrics"]}):
        out[key] = float(np.mean([r["metrics"][key] for r in rows if r["metrics"]]))
    for k in sorted({k for r in rows for k in r["ms"]}):
        out[k + "_ms"] = np.percentile(
            [r["ms"][k] for r in rows if k in r["ms"]], [50, 95]
        ).tolist()
    return out


def build(docs, policy, dense=None):
    t = perf_counter()
    cfg = config(size=256 if policy == "semantic" else int(policy))
    cs = list(chunks(docs, cfg, "semantic" if policy == "semantic" else "fixed"))
    db = Index(cs, cfg, dense)
    info = dict(
        seconds=perf_counter() - t,
        chunks=len(cs),
        peak_mib=rss(),
        faiss_bytes=len(faiss.serialize_index(db.db)) if dense else 0,
        lexical_terms=sum(len(x) for x in db.bm.doc_freqs),
        max_tokens={
            k: max(len(encode(k, prefix(k, False) + c.text)) for c in cs)
            for k in ["bge", "e5"]
        },
        truncations=0,
    )
    print(policy, dense, info, flush=True)
    return db, info


def interval(c):
    return [c.doc.name, c.start, c.end]


def retrieve(db, q, mode, count):
    hits, ms = db.search(q["question"], mode)
    start = perf_counter()
    packed, n = pack(hits, config(passages=count))
    ms["pack"] = (perf_counter() - start) * 1000
    m = metrics(q["groups"], [c for c, s in hits], db.cs, packed)
    return dict(
        id=q["id"],
        ranking=[interval(c) + [s] for c, s in hits],
        packed=[interval(c) for c in packed],
        tokens=n,
        metrics=m,
        ms=ms,
    )


def checkpoint(path, key, fn):
    if path.exists():
        try:
            item = read(path)
            if digest([key, item["value"]]) == item["digest"]:
                return item["value"]
        except (ValueError, KeyError, TypeError):
            pass
    val = fn()
    save(path, dict(value=val, digest=digest([key, val])))
    return val


def warm():
    t = perf_counter()
    for name in ["bge", "e5", "qa", "cross"]:
        model(name)
    return perf_counter() - t


def develop():
    docs = corpus()
    qs = [q for q in questions(docs) if q["split"] == "dev"]
    key = fingerprint()
    out = dict(
        run=key, environment=environment(), model_load_s=warm(), builds={}, scores={}
    )
    base = Path(".local") / key

    def trial(policy, dense):
        db, info = build(docs, policy, dense)
        out["builds"][policy + dense] = info
        return db

    def run(db, name, mode, count=5):
        rows = [
            checkpoint(
                base / name / q["id"],
                key + name + q["id"],
                lambda: retrieve(db, q, mode, count),
            )
            for q in qs
        ]
        out["scores"][name] = summary(rows)
        print(name, out["scores"][name], flush=True)
        return rows

    def score(k):
        r = out["scores"][k]
        return r["R5"], r["MRR"]

    indexes = {}
    for name in ["bge", "e5"]:
        indexes[name] = trial("256", name)
        run(indexes[name], name, "dense")
    dense = max(indexes, key=score)
    db = indexes[dense]
    run(db, "bm25", "bm25")
    run(db, "256", "hybrid")
    run(db, "rerank", "rerank")
    by = {"256": db}
    for policy in ["128", "512", "semantic"]:
        by[policy] = trial(policy, dense)
        run(by[policy], policy, "hybrid")
    chosen = max(by, key=score)
    for count in [3, 8]:
        run(by[chosen], "pack" + str(count), "hybrid", count)
    k = max(
        [5, 3, 8],
        key=lambda i: out["scores"][chosen if i == 5 else "pack" + str(i)]["packed"],
    )
    out["selected"] = dict(policy=chosen, dense=dense, count=k)
    out["peak_mib"] = rss()
    save("results/development.json", out)
    print(out["selected"])


if __name__ == "__main__":
    develop()
