"""Render the prose tables and failure examples after a completed research run."""

from pathlib import Path
from citelens.settings import read
from citelens.evidence import questions
from citelens.report import issues

stats = read("results/summary.json")
s = stats["systems"]
run = read("results/run.json")
dev = read("results/development.json")
frozen = read("results/freeze.json")
qs = {q["id"]: q for q in questions()}
rows = read("results/records.json")
a = s["bm25"]
b = s["rerank"]
ci = stats["intervals"]["rerank-bm25"]["R5"]["delta"]
lo, hi = ci["ci"]
primary = f"""On 56 answerable held-out questions, BM25 reached **{a["R5"]:.1%}** Recall@5, hybrid reached **{s["hybrid"]["R5"]:.1%}**, and reranked hybrid reached **{b["R5"]:.1%}**. The paired reranked change from BM25 was **{100 * ci["mean"]:+.1f} percentage points** (95% cluster bootstrap interval {100 * lo:+.1f} to {100 * hi:+.1f}, {ci["valid"]:,} valid resamples). Across all 70 questions, median retrieval took {a["retrieval_ms"][0]:,.1f} ms for BM25 and {b["retrieval_ms"][0]:,.1f} ms for reranked hybrid. All labels are provisional."""
primary += (
    " The interval includes zero. The data do not establish an improvement."
    if lo <= 0 <= hi
    else " The interval excludes zero under the provisional labels. Human verification remains necessary."
)
primary += f" Normalized answer exact match was {a['em']:.1%} with BM25 and {b['em']:.1%} with reranking."


def update_readme():
    path = Path("README.md")
    marker = "<!-- measured -->"
    text = path.read_text()
    if text.count(marker) != 2:
        raise ValueError("README.md must contain two measured section markers")
    before, _, after = text.split(marker)
    lines = [
        "| Retrieval method | Recall@1 | Recall@5 | Median retrieval | Answer exact match |",
        "| --- | ---: | ---: | ---: | ---: |",
    ]
    methods = [("BM25", a), ("Hybrid", s["hybrid"]), ("Hybrid + reranking", b)]
    for label, result in methods:
        em = f"{result['em']:.1%}" if result.get("em") is not None else "Retrieval only"
        lines.append(
            f"| {label} | {result['R1']:.1%} | {result['R5']:.1%} "
            f"| {result['retrieval_ms'][0]:,.1f} ms | {em} |"
        )
    lines.extend(
        [
            "",
            f"Reranking changed Recall@5 by **{ci['mean'] * 100:+.1f} percentage points** "
            f"compared with BM25. The 95% paired cluster bootstrap interval was "
            f"{lo * 100:+.1f} to {hi * 100:+.1f} points ({ci['valid']:,} resamples). "
            + (
                "The interval includes zero, so a gain remains uncertain."
                if lo <= 0 <= hi
                else "The estimate depends on the provisional labels."
            ),
            "",
            f"Answer quality was the main limitation. Exact match uses normalized answers on "
            f"{a['em_n']} questions. Of the {a['n'] - a['answerable']} questions without supporting "
            f"evidence, the reader answered {a['fn']} with BM25 and {b['fn']} with reranking "
            "when it should have declined.",
        ]
    )
    path.write_text(
        before + marker + "\n\n" + "\n".join(lines) + "\n\n" + marker + after
    )


update_readme()


def pct(x):
    return f"{x:.1%}" if x is not None else "N/A"


def table(mapping, fields):
    out = [
        "| System | " + " | ".join(fields) + " |",
        "| --- |" + " --- |" * len(fields),
    ]
    for name, m in mapping.items():
        out.append("| " + name + " | " + " | ".join(pct(m[f]) for f in fields) + " |")
    return "\n".join(out)


lines = [
    "# Evidence retrieval and local answers",
    primary,
    "## Development choices",
    "Thirty questions were used for selection, including 24 with labeled evidence. The complete trial settings, token limits, cold load and index costs are in [development.json](../results/development.json). Rows labeled pack3 and pack8 change only the number of retained passages. The other rows use five.",
    table(dev["scores"], ["R1", "R3", "R5", "MRR", "packed"]),
    f"""BGE and E5 tied at rank five. E5 won by reciprocal rank. Hybrid selected {dev["selected"]["policy"]}-token windows, with {dev["selected"]["count"]} passages under a 2,000-token budget. More passages need not yield more facts once the budget fills. The development reranker trial used 256-token windows. The common reader margin of {frozen["threshold"]} maximized development balanced accuracy with ties resolved by coverage, then higher threshold. See [the calibration grid](../results/freeze.json).""",
    "## Matched test comparison",
    table(s, ["R1", "R3", "R5", "R10", "MRR", "all5", "nDCG10", "packed"]),
    "R@k is mean required-group coverage. all5 requires every fact at rank five. Binary nDCG uses all matching chunks in the shared pool as its ideal set. MRR and nDCG are expressed as percentages. Unknown alternatives are uncredited. Comparisons other than the primary are exploratory.",
    "| Contrast | Recall@5 change in points | Paired 95% interval | Valid draws |\n| --- | --- | --- | --- |",
]
for name, v in stats["intervals"].items():
    d = v["R5"]["delta"]
    lines[-1] += (
        f"\n| {name} | {d['mean'] * 100:+.1f} | {d['ci'][0] * 100:+.1f} to {d['ci'][1] * 100:+.1f} | {d['valid']} |"
    )
lines += [
    "## Reader and abstention",
    table(
        {"bm25": a, "rerank": b},
        [
            "em",
            "f1",
            "numeric",
            "coverage",
            "em_answered",
            "f1_answered",
            "validity",
            "support_proxy",
        ],
    ),
    table(
        {"bm25": a, "rerank": b},
        ["precision", "recall", "abstention_f1", "false_answer", "false_refusal"],
    ),
]
for name, m in [("BM25", a), ("Reranked hybrid", b)]:
    lines.append(
        f"{name} answered {m['tn']} of {m['answerable']} answerable questions and wrongly refused {m['fp']}. It refused {m['tp']} of 14 absent questions and falsely answered {m['fn']}. The number/unit subset contained {m['numeric_n']} questions. {m['valid']} of {m['claims']} claim citations validated structurally and {m['supported']} passed the strict automatic support proxy. All returned claims have citations by construction. Reader input and response tokens totaled {m['input_tokens']:,} and {m['output_tokens']:,}."
    )
lines += [
    "Exact match and token F1 charge wrong refusals as zero. The numeric proxy compares ordered numbers and recognized measurements. The support proxy checks overlap of quoted intervals with gold evidence and requires all claim tokens in the reference. It cannot judge entailment. Literal IDs, formatting, synonymous phrasing and additional correct context affect these scores. No human or RAGAS judgments are included.",
    "## Inspecting failures",
    "Examples below are the first observed reranked case in each available category. Read the quotes in [records.json](../results/records.json) alongside [the labels](../data/eval/questions.jsonl). A mismatch is a review flag.",
]
for label in [
    "Missing evidence",
    "Reference mismatch",
    "False refusal",
    "False answer",
]:
    r = next((r for r in rows if r["mode"] == "rerank" and label in issues(r)), None)
    if r:
        q = qs[r["id"]]
        lines.append(
            f"**{label} · {r['id']}**  {q['question']}\n\nThe reference is “{q['reference']}”. The reader returned “{r['answer']['text']}”. Top five files were "
            + ", ".join(h[0] for h in r["ranking"][:5])
            + "."
        )
lines += [
    "## Cost",
    "| System | Retrieval median / p95 | Reader median / p95 | Total median / p95 |\n| --- | --- | --- | --- |",
]
for name, m in s.items():

    def timing(key):
        return " / ".join(f"{v:,.1f}" for v in m[key]) + " ms" if key in m else "N/A"

    lines[-1] += (
        f"\n| {name} | {timing('retrieval_ms')} | {timing('reader_ms')} | {timing('end_to_end_ms')} |"
    )
lines += [
    f"""Single-query CPU inference on a shared AMD EPYC 7763 guest with a two-core quota and 8 GiB memory limit. Other checks overlapped parts of the run. Cold model loading took {run["cold_load_s"]:.1f} s. Building {run["build"]["chunks"]} chunks took {run["build"]["seconds"]:.1f} s. The exact FAISS index occupied {run["build"]["faiss_bytes"]:,} serialized bytes alongside {run["build"]["lexical_terms"]:,} lexical term-document entries. Process peak RSS reached {run["peak_mib"]:.1f} MiB for the combined study. This cannot isolate per-mode marginal RAM. No GPU memory was used. All observations are uncached. End-to-end is the sum of measured retrieval, packing and reading stages, excluding scoring, disk writes and UI. The completed run recorded {run["failures"]} system failures.""",
    "## Interpretation and limits",
    "The collection contains similar HTTP response descriptions. Many questions ask for status numbers and some references are header rows. This favors certain retrieval cues and does not establish general document QA performance. Review the 100 drafts, adjudicate near misses, and collect fresh held-out labels covering tables, scans, negation and conflicting revisions. The live app has additional support checks exercised separately on synthetic PDFs. No accuracy on private uploads is implied.",
    "Sources include [the run](../results/run.json), [summaries and paired intervals](../results/summary.json), [timing](../results/timing.csv), [failures](../results/failures.json), [question review](../data/eval/review.csv) and [license details](ATTRIBUTION.md).",
]
Path("docs/REPORT.md").write_text("\n\n".join(lines) + "\n")

# Secondary slices are descriptive. Deliberately show tiny denominators.
indexed = {(r["id"], r["mode"]): r for r in rows}
subgroups = [
    "## When did search help?",
    "These slices are exploratory. A single question can dominate a small category.",
    "| Question type | n | BM25 | Hybrid | Reranked | Better / equal / worse than BM25 |\n| --- | --- | --- | --- | --- | --- |",
]
for category in sorted(
    {q["type"] for q in qs.values() if q["answerable"] and q["split"] == "test"}
) + ["All"]:
    ids = [
        i
        for i, q in qs.items()
        if q["answerable"] and q["split"] == "test" and category in (q["type"], "All")
    ]

    def recall(i, mode):
        return indexed[i, mode]["metrics"]["R5"]

    scores = [
        pct(sum(recall(i, k) for i in ids) / len(ids))
        for k in ("bm25", "hybrid", "rerank")
    ]
    changes = [recall(i, "rerank") - recall(i, "bm25") for i in ids]
    wins = sum(x > 0 for x in changes)
    losses = sum(x < 0 for x in changes)
    subgroups[-1] += (
        f"\n| {category} | {len(ids)} | "
        + " | ".join(scores)
        + f" | {wins} / {len(ids) - wins - losses} / {losses} |"
    )
for direction in (1, -1):
    row = next(
        (
            r
            for r in rows
            if r["mode"] == "rerank"
            and r["answerable"]
            and direction * (recall(r["id"], "rerank") - recall(r["id"], "bm25")) > 0
        ),
        None,
    )
    if row:
        uid = row["id"]
        scores = " → ".join(pct(recall(uid, k)) for k in ("bm25", "hybrid", "rerank"))
        subgroups.append(
            f"**{uid}** · {qs[uid]['question']}  Evidence recall from BM25 through fusion to reranking was {scores}. The reader returned “{row['answer']['text']}”."
        )
path = Path("docs/REPORT.md")
path.write_text(
    path.read_text().replace(
        "## Reader and abstention",
        "\n\n".join(subgroups) + "\n\n## Reader and abstention",
    )
)
