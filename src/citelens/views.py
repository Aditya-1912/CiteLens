from pathlib import Path
import streamlit as st
import pandas as pd
from .settings import read
from .evidence import questions
from .report import issues, MODES


def load():
    root = Path("results")
    try:
        return (
            read(root / "summary.json"),
            read(root / "records.json"),
            {q["id"]: q for q in questions()},
        )
    except (OSError, ValueError):
        st.info(
            "No readable benchmark results yet. Run the evaluation or import a verified archive."
        )
        st.stop()


def evaluate_page():
    st.title("Evaluation")
    stats, rows, qs = load()
    counts = stats["systems"]["bm25"]
    st.caption(
        f"Provisional · {counts['n']} held-out questions · {counts['answerable']} answerable · 0 human approvals"
    )
    st.subheader("Evidence coverage")
    cols = st.columns(3)
    for col, k in zip(cols, MODES):
        m = stats["systems"][k]
        col.metric(k.upper() if k == "bm25" else k.title(), f"{m['R5']:.1%}")
        col.caption(f"Median retrieval {m['retrieval_ms'][0]:,.1f} ms")
    ci = stats["intervals"]["rerank-bm25"]["R5"]["delta"]
    low, high = ci["ci"]
    st.info(
        f"Reranked hybrid vs BM25 · {100 * ci['mean']:+.1f} percentage points at rank 5 · paired 95% interval [{100 * low:+.1f}, {100 * high:+.1f}]"
    )
    kind = st.selectbox(
        "Answerable question type",
        ["All"]
        + sorted(
            {q["type"] for q in qs.values() if q["answerable"] and q["split"] == "test"}
        ),
    )
    subset = [
        dict(system=r["mode"], **r["metrics"])
        for r in rows
        if r["answerable"] and (kind == "All" or qs[r["id"]]["type"] == kind)
    ]
    frame = pd.DataFrame(subset).groupby("system").mean()
    st.caption(f"Macro recall · {len(subset) // 3} questions per system")
    st.bar_chart(
        frame[["R1", "R3", "R5", "R10", "packed"]].T,
        stack=False,
        color=["#8499a5", "#2d6598", "#087e72"],
    )
    st.dataframe(frame.round(3))
    st.subheader("Reader quality")
    st.caption(
        "Full paired sample. EM means normalized exact match. Human support judgments are pending."
    )
    st.dataframe(
        pd.DataFrame(
            {
                k: {
                    m: v[m]
                    for m in [
                        "em",
                        "f1",
                        "coverage",
                        "false_answer",
                        "false_refusal",
                        "validity",
                    ]
                }
                for k, v in stats["systems"].items()
                if "em" in v
            }
        ).T.round(3)
    )


def failure_page():
    st.title("Failures")
    _, rows, qs = load()
    st.caption(
        "Measured misses and automatic review flags. A reference mismatch can still be a valid answer."
    )
    mode = st.selectbox("System", MODES, index=2)
    group = [r for r in rows if r["mode"] == mode and issues(r)]
    label = st.selectbox(
        "Issue", ["All"] + sorted({i for r in group for i in issues(r)})
    )
    group = [r for r in group if label == "All" or label in issues(r)]
    st.write(f"{len(group)} questions")
    for r in group:
        q = qs[r["id"]]
        with st.expander(q["question"]):
            st.caption(" · ".join(issues(r)))
            st.text("Reference  " + q["reference"])
            if "answer" in r:
                st.text("Response  " + r["answer"]["text"])
                for c in r["answer"]["claims"]:
                    st.text(c["document"] + " · " + c["quote"])
            st.text("Top five  " + ", ".join(x[0] for x in r["ranking"][:5]))
            for g in q["groups"]:
                st.text("Expected  " + g[0]["doc"] + " · " + g[0]["quote"])
