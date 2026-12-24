"""Thin Streamlit client. Uploaded bytes and indexes stay inside this session."""

from html import escape
from pathlib import Path
import streamlit as st
from citelens.documents import Library
from citelens.search import Index, chunks
from citelens.settings import config, read
from citelens.answers import UPLOAD
from citelens.chat import ask
from citelens.models import model

st.set_page_config(
    page_title="CiteLens", page_icon=":material/document_search:", layout="wide"
)
st.html(Path("src/citelens/style.css"))
s = st.session_state
s.setdefault("library", Library())
s.setdefault("messages", [])
s.setdefault("epoch", 0)
lib = s.library


def clear():
    s.messages = []
    s.pop("index", None)
    s.pop("indexed", None)


def remove(name):
    lib.remove(name)
    clear()


@st.dialog("Document viewer", width="large")
def viewer(name):
    doc = lib.files[name]
    st.text(name)
    for flag in sorted(set(doc.flags))[:8]:
        st.caption(flag)
    if doc.blocks[0].page is not None:
        pages = list(dict.fromkeys(b.page for b in doc.blocks))
        page = st.selectbox("Physical page", pages, key="view" + doc.version)
        blocks = [b for b in doc.blocks if b.page == page]
        text = doc.text[blocks[0].start : blocks[-1].end]
    else:
        text = doc.text
    if len(text) > 8000:
        part = st.number_input(
            "Text segment",
            1,
            (len(text) + 7999) // 8000,
            1,
            key="segment" + doc.version,
        )
        text = text[(part - 1) * 8000 : part * 8000]
    with st.container(height=390):
        st.text(text)


def library():
    st.markdown("#### Documents")
    files = st.file_uploader(
        "Add documents",
        type=["pdf", "docx", "md", "markdown", "txt"],
        accept_multiple_files=True,
        key=f"files{s.epoch}",
        label_visibility="collapsed",
    )
    if files:
        progress = st.progress(0, "Reading documents")
        errors = []
        for i, f in enumerate(files):
            try:
                lib.put(f.name, f.getvalue())
                clear()
            except Exception:
                errors.append(f.name)
            progress.progress(
                (i + 1) / len(files), text=f"Processed {i + 1} of {len(files)}"
            )
        s.errors = errors
        s.epoch += 1
        st.rerun()
    if s.get("errors"):
        st.warning(
            "Some files could not be read. Check the file format, size and session limits."
        )
        st.text(", ".join(s.errors))
    for name, d in list(lib.files.items()):
        col, trash = st.columns([5, 1], vertical_alignment="center")
        with col:
            safe_name = name.replace("[", "［").replace("]", "］").replace("!", "！")
            if st.button(
                safe_name,
                icon=":material/description:",
                key="viewfile" + d.id,
                width="stretch",
            ):
                viewer(name)
        trash.button(
            "Remove",
            icon=":material/delete:",
            help=f"Remove {name}",
            key="remove" + d.id,
            on_click=remove,
            args=(name,),
        )
    if lib.files:
        st.caption(
            "1 document"
            if len(lib.files) == 1
            else f"{len(lib.files)} files · {len(lib.unique())} unique documents"
        )
    else:
        st.caption("PDF, DOCX, TXT or Markdown · 12 MB each")
    st.divider()
    return st.selectbox(
        "Search mode",
        ["Hybrid", "Hybrid + reranking", "Keywords"],
        help="Hybrid combines keywords with E5. Reranking adds a slower cross-encoder. Keywords uses BM25. All use a local span reader.",
    )


def illustration():
    st.markdown(
        """<div class="welcome"><svg width="176" height="146" viewBox="0 0 176 146" fill="none">
<ellipse cx="87" cy="129" rx="64" ry="7" fill="#edf4f3"/>
<rect x="31" y="28" width="75" height="93" rx="9" fill="#d5eee8" stroke="#89c8bb" transform="rotate(-12 68 74)"/>
<path d="M62 19 Q62 12 70 12 H113 L134 33 V111 Q134 120 126 120 H70 Q62 120 62 111Z" fill="white" stroke="#35636a" stroke-width="2.4"/>
<path d="M113 13 V26 Q113 33 120 33 H134" stroke="#35636a" stroke-width="2.4"/>
<path d="M76 42 H99 M76 55 H119 M76 67 H119 M76 79 H101 M76 91 H88" stroke="#9ab6b8" stroke-width="4" stroke-linecap="round"/>
<path d="M76 55 H114" stroke="#e9b358" stroke-width="7" stroke-linecap="round"/>
<circle cx="120" cy="90" r="23" fill="#e6faf6" fill-opacity=".9" stroke="#087e72" stroke-width="5"/>
<path d="M137 107 L154 124" stroke="#087e72" stroke-width="9" stroke-linecap="round"/>
<path d="M110 89 H130 M110 97 H122" stroke="#087e72" stroke-width="3" stroke-linecap="round"/>
<path d="M23 13 V29 M15 21 H31 M148 43 V55 M142 49 H154" stroke="#dea43b" stroke-width="3" stroke-linecap="round"/>
</svg><h1>Ask your documents</h1><p>Add a file to start a conversation.<br>Each answer links back to a supporting passage.</p></div>""",
        unsafe_allow_html=True,
    )


def show(result):
    with st.chat_message("assistant", avatar=":material/document_search:"):
        st.text(result["text"])
        if result["reason"] == "compare sources":
            st.caption(
                "These passages may describe different facts or conflict. Compare the sources before relying on them."
            )
        for c in result["claims"]:
            i = c["start"] - c["quote_start"]
            j = c["end"] - c["quote_start"]
            t = c["quote"]
            st.html(
                f'<div class="citation"><b>{escape(c["document"])}</b> &nbsp; · &nbsp; {escape(c["location"])}<div>{escape(t[:i])}<mark>{escape(t[i:j])}</mark>{escape(t[j:])}</div></div>'
            )
        if "total_ms" in result and not result["abstained"]:
            with st.expander(f"{result['mode']}  ·  {result['total_ms']:.0f} ms"):
                st.json(
                    dict(
                        stage_ms=result["ms"],
                        first_score=result["top_score"],
                        reader_margin=result["best_margin"],
                        support_score=result.get("support_score"),
                        reader_ms=result["reader_ms"],
                        evidence_tokens=result["evidence_tokens"],
                    )
                )


def offline_search():
    """Retrieval diagnostic only. No unsupported automatic answer on model failure."""
    with st.expander("Search passages only"):
        st.caption("Keyword matches only. The reader is unavailable.")
        term = st.text_input("Find a passage", max_chars=120)
        if term.strip():
            cfg = config()
            db = Index(list(chunks(lib.unique(), cfg, neural=False)), cfg)
            hits, _ = db.search(term, "bm25")
            if not hits:
                st.caption("No keywords matched.")
            for chunk, _ in hits[:3]:
                st.text(
                    chunk.doc.name + " · " + chunk.doc.location(chunk.start, chunk.end)
                )
                st.text(chunk.text)


def ask_page():
    with st.sidebar:
        mode = library()
    a, b = st.columns([4, 1], vertical_alignment="center")
    a.markdown("### Document chat")
    if s.messages:
        b.button("Clear chat", on_click=lambda: s.update(messages=[]))
    st.divider()
    selected = {"Hybrid": "hybrid", "Hybrid + reranking": "rerank", "Keywords": "bm25"}[
        mode
    ]
    active = selected != "bm25"
    if lib.files and s.get("indexed") != active:
        with st.status("Preparing search index…") as status:
            try:
                st.write("Checking local models and token limits…")
                model("qa")
                if selected == "rerank":
                    model("cross")
                cfg = config()
                cs = list(chunks(lib.unique(), cfg, neural=active))
                st.write(f"Indexing {len(cs)} passages…")
                s.index = Index(cs, cfg, "e5" if active else None)
                s.indexed = active
                status.update(label="Documents ready", state="complete", expanded=False)
            except Exception:
                s.pop("index", None)
                s.pop("indexed", None)
                status.update(label="Index unavailable", state="error")
                st.error(
                    "Check model downloads and file limits. Try Keywords for a smaller index."
                )
    if lib.files and "index" not in s:
        offline_search()
    if not s.messages:
        if not lib.files:
            illustration()
        else:
            st.caption(
                "Ask a specific question about your files. Select a filename to preview its text."
            )
    for q, r in s.messages:
        with st.chat_message("user", avatar=":material/person:"):
            st.text(q)
        show(r)
    q = st.chat_input(
        "Ask a question about your documents…" if lib.files else UPLOAD, max_chars=500
    )
    if q:
        if lib.files and "index" not in s:
            st.warning("Search is unavailable. Check the index and try again.")
            return
        try:
            with st.spinner("Checking supporting passages…"):
                freeze = Path("results/freeze.json")
                r = ask(
                    s.get("index"),
                    q,
                    selected,
                    read(freeze)["threshold"] if freeze.exists() else 0,
                )
                r["mode"] = mode
            s.messages = (s.messages + [(q, r)])[-30:]
            st.rerun()
        except ValueError:
            st.warning("Try a shorter question.")
        except Exception:
            st.error(
                "The local reader could not finish. Check the model files and retry."
            )


def evaluation():
    from citelens.views import evaluate_page

    evaluate_page()


def failures():
    from citelens.views import failure_page

    failure_page()


def about():
    st.title("About CiteLens")
    st.markdown("""CiteLens searches your uploads in English. It quotes a local reader's best matching span and checks the quote against the original location. For unsupported questions it replies **Question out of context.**

**Check an answer** by opening the source file at the displayed physical page or section. Verify the highlighted words, their units and any exceptions in surrounding text. Scans, tables, conflicting revisions and multi-step questions are harder. A valid quote can still answer the wrong question.

**Privacy** · The first search downloads public model files. Inference runs on the Streamlit server. Files, search indexes and up to 30 chat turns stay in session memory. Removing or changing files clears chat and invalidates the index. Avoid uploading secrets to an untrusted host.

**Benchmark** · Evaluation and Failures use a separate English corpus of 60 MDN HTTP status pages. They never use your uploads. MDN contributors, [CC BY-SA 2.5](https://creativecommons.org/licenses/by-sa/2.5/). See the repository manifest for attribution and the frozen plan for scoring.""")


pages = [
    st.Page(
        fn,
        title=title,
        icon=f":material/{icon}:",
        default=i == 0,
        url_path=None if i == 0 else title.lower(),
    )
    for i, (fn, title, icon) in enumerate(
        [
            (ask_page, "Ask", "chat_bubble_outline"),
            (evaluation, "Evaluation", "bar_chart"),
            (failures, "Failures", "rule"),
            (about, "About", "info"),
        ]
    )
]
page = st.navigation(pages, position="hidden")
with st.sidebar:
    st.html('<div class="brand"><span>❝</span> CiteLens</div>')
    for p in pages:
        st.page_link(p)
    st.divider()
page.run()
