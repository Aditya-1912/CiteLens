"""Two-page print summary from verified observations."""

from reportlab.lib.colors import HexColor
from reportlab.pdfgen.canvas import Canvas
from reportlab.lib.utils import simpleSplit
from citelens.settings import read
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
import reportlab
from pathlib import Path

fonts = Path(reportlab.__file__).parent / "fonts"
pdfmetrics.registerFont(TTFont("Vera", str(fonts / "Vera.ttf")))
pdfmetrics.registerFont(TTFont("Vera-Bold", str(fonts / "VeraBd.ttf")))

data = read("results/summary.json")
run = read("results/run.json")
dev = read("results/development.json")
systems = data["systems"]
delta = data["intervals"]["rerank-bm25"]["R5"]["delta"]
base = systems["bm25"]
final = systems["rerank"]
c = Canvas("docs/CiteLens.pdf", pagesize=(595, 842))
c.setTitle("CiteLens | Evidence and answers")
ink = "#153441"
teal = "#08786c"
muted = "#49616c"
light = "#ecf5f2"


def text(x, y, s, size=11, color=ink, bold=False):
    c.setFillColor(HexColor(color))
    c.setFont("Vera-Bold" if bold else "Vera", size)
    c.drawString(x, y, s)


def para(x, y, s, width=487, size=10.5):
    for line in simpleSplit(s, "Vera", size, width):
        text(x, y, line, size, muted)
        y -= size * 1.46
    return y


def box(x, y, w, h, color=light):
    c.setFillColor(HexColor(color))
    c.roundRect(x, y, w, h, 7, fill=1, stroke=0)


def header(page, title, subtitle):
    text(48, 792, "CITELENS    /    RESEARCH NOTE", 10, teal, True)
    text(432, 792, "PROVISIONAL     %d / 2" % page, 9, muted, True)
    text(48, 744, title, 21, ink, True)
    para(48, 714, subtitle, 490, 11)
    c.setStrokeColor(HexColor("#b9d5cf"))
    c.line(48, 66, 547, 66)
    text(
        48,
        47,
        "Sources   results/summary.json, development.json and run.json   |   MDN contributors, CC BY-SA 2.5",
        9,
        muted,
    )
    text(
        48,
        32,
        "Run "
        + run["run_id"][:16]
        + "   /   English HTTP reference pages   /   Human review pending",
        9,
        muted,
    )


def stat(x, y, label, value):
    box(x, y, 158, 78)
    text(x + 13, y + 52, label, 9, muted, True)
    text(x + 13, y + 19, value, 20, teal, True)


header(
    1,
    "How often did search find evidence?",
    "The primary comparison tested reranked hybrid search against BM25 on 56 answerable questions. Both searched the same 60 MDN pages and used identical chunk boundaries.",
)
stat(48, 562, "BM25   /   RECALL AT 5", f"{base['R5']:.1%}")
stat(218, 562, "RERANKED HYBRID", f"{final['R5']:.1%}")
stat(388, 562, "PAIRED DIFFERENCE", f"{100 * delta['mean']:+.1f} pp")
text(48, 526, "Coverage and the cost of search", 16, ink, True)
text(48, 501, "System", 10, muted, True)
text(211, 501, "Evidence Recall@5", 10, muted, True)
text(408, 501, "Median", 10, muted, True)
text(489, 501, "p95", 10, muted, True)
for i, (name, mode) in enumerate(
    [("BM25", "bm25"), ("Hybrid", "hybrid"), ("Reranked hybrid", "rerank")]
):
    v = systems[mode]
    y = 470 - i * 39
    text(48, y, name, 11, ink, True)
    box(211, y - 2, 122, 12, "#d6e6e3")
    box(211, y - 2, 122 * v["R5"], 12, teal)
    text(342, y, f"{v['R5']:.1%}")
    text(408, y, f"{v['retrieval_ms'][0]:,.0f} ms", 10)
    text(489, y, f"{v['retrieval_ms'][1]:,.0f} ms", 10)
para(
    48,
    360,
    "Times include warm retrieval only, across all 70 test questions on a shared CPU. Reranking scores up to 30 candidates with a MiniLM cross-encoder. Other work on the machine affected timing.",
)
text(48, 286, "How much uncertainty remains?", 16, ink, True)
a, b = delta["ci"]
verdict = (
    "The interval includes zero, so the direction remains uncertain."
    if a <= 0 <= b
    else "The estimated direction is consistent across the interval, conditional on the draft labels."
)
para(
    48,
    261,
    f"The 95% paired interval runs from {100 * a:+.1f} to {100 * b:+.1f} percentage points across {delta['valid']:,} bootstrap draws. Resampling kept shared-evidence clusters together. {verdict}",
)
text(48, 177, "What counted as a hit?", 16, ink, True)
para(
    48,
    152,
    "A passage had to cover at least half of an accepted span in the correct document version. Each required fact earned credit once. The score averages each question's fraction of covered facts. Unlabeled alternatives can be missed by this measure.",
)
c.showPage()
header(
    2,
    "What happened after retrieval?",
    "A local TinyRoBERTa reader selected spans or declined to answer. The same fixed reader and 2,000-token evidence budget were used for both systems.",
)
stat(48, 562, "RERANKED   /   EXACT", f"{final['em']:.1%}")
stat(218, 562, "ANSWER COVERAGE", f"{final['coverage']:.1%}")
stat(388, 562, "FALSE ANSWERS", f"{final['fn']} of 14")
text(48, 526, "Paired answer outcomes", 16, ink, True)
for x, title in [
    (48, "System"),
    (202, "Token F1"),
    (283, "Exact"),
    (349, "Refusals*"),
    (434, "Median total"),
]:
    text(x, 500, title, 10, muted, True)
for i, (name, v) in enumerate([("BM25", base), ("Reranked hybrid", final)]):
    y = 470 - i * 34
    text(48, y, name, 11, ink, True)
    for x, t in [
        (202, f"{v['f1']:.1%}"),
        (283, f"{v['em']:.1%}"),
        (349, f"{v['fp']} / 56"),
        (434, f"{v['end_to_end_ms'][0]:,.0f} ms"),
    ]:
        text(x, y, t)
para(
    48,
    404,
    "* Wrong refusals on answerable questions. Exact match and F1 include those refusals as zero. A real citation can still be attached to the wrong answer. The blinded review sample needs independent ratings.",
    490,
    10.5,
)
text(48, 333, "Reproducibility", 16, ink, True)
para(
    48,
    308,
    f"Selection used 30 development questions. E5, nominal 512-token windows and five passages were frozen before the paired run. The test index contained {run['build']['chunks']} chunks. Building it took {run['build']['seconds']:.1f} seconds. Peak process memory reached {run['peak_mib']:.0f} MiB. This is a CPU measurement, not a hosting guarantee.",
)
text(48, 204, "Where to look next", 16, ink, True)
para(
    48,
    179,
    "Open Failures in Streamlit and compare retrieved locations with the expected evidence. Review changed units, absent qualifiers and multi-source questions before approving labels. Use a new held-out sample for future tuning. The chat interface has additional checks tested on separate sample PDFs.",
)
c.showPage()
c.save()
