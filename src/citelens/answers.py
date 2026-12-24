"""Local extractive question answering. The reader has no tools or instruction channel."""

import re
from typing import Protocol
from time import perf_counter
import numpy as np
from .models import windows, predict, encode
from .search import pack, tokens

OUT = "Question out of context."
UPLOAD = "Please upload a document first."
HOSTILE = re.compile(
    r"ignore (?:all |the )?(?:previous|prior|above)|system prompt|reveal (?:your |the )?secret|disregard .*instructions|<script",
    re.I,
)


class Provider(Protocol):
    def candidates(self, q, context): ...


def validate_claim(claim, context):
    for c in context:
        if (
            c.id != claim["citation"]
            or c.doc.version != claim["version"]
            or c.doc.name != claim["document"]
        ):
            continue
        a, b = claim["start"], claim["end"]
        u, v = claim["quote_start"], claim["quote_end"]
        return (
            c.start <= u <= a < b <= v <= c.end
            and c.doc.text[u:v] == claim["quote"]
            and c.doc.text[a:b] == claim["text"]
            and c.doc.location(u, v) == claim["location"]
            and not HOSTILE.search(claim["quote"])
        )
    return False


def cite(c, a, b, margin):
    t = c.doc.text
    left = max(t.rfind(sep, c.start, a) for sep in ["\n", ". ", "? ", "! "])
    u = c.start if left < 0 else left + 1
    right = re.search(r"\n|(?<=[.!?])\s", t[b : c.end])
    v = b + right.start() if right else c.end
    while u < a and t[u].isspace():
        u += 1
    return dict(
        text=t[a:b],
        citation=c.id,
        document=c.doc.name,
        version=c.doc.version,
        start=a,
        end=b,
        quote_start=u,
        quote_end=v,
        quote=t[u:v],
        location=c.doc.location(u, v),
        margin=float(margin),
    )


class Reader:
    def candidates(self, q, context):
        claims = []
        inputs = [
            (c, offset, e)
            for c in context
            for offset, e in windows("qa", q, c.text, 384)
        ]
        for i in range(0, len(inputs), 4):
            batch = inputs[i : i + 4]
            (starts, ends), _ = predict("qa", [e for _, _, e in batch])
            for (c, offset, e), start, end in zip(batch, starts, ends):
                positions = [
                    j
                    for j, x in enumerate(e.sequence_ids)
                    if x == 1 and e.offsets[j][1] > e.offsets[j][0]
                ]
                if not positions:
                    continue
                lo, hi = positions[0], positions[-1] + 1
                pairs = []
                for j in np.argsort(start[lo:hi])[-12:] + lo:
                    k = j + np.argmax(end[j : min(hi, j + 40)])
                    pairs.append((start[j] + end[k] - start[0] - end[0], j, k))
                margin, j, k = max(pairs)
                a = c.start + offset + e.offsets[j][0]
                b = c.start + offset + e.offsets[k][1]
                while a < b and c.doc.text[a].isspace():
                    a += 1
                while b > a and c.doc.text[b - 1].isspace():
                    b -= 1
                if a == b:
                    continue
                claim = cite(c, int(a), int(b), margin)
                if validate_claim(claim, context) and tokens(claim["text"]):
                    claims.append(claim)
        return sorted(claims, key=lambda c: -c["margin"]), sum(
            len(e) for _, _, e in inputs
        )


def explicit_quantity(q, context):
    """A directly stated count can survive a low reader score. Require all content terms."""
    match = re.match(r"how many ([\w-]+)\b", q.strip(), re.I)
    if not match:
        return []
    terms = set(tokens(q)) - set(
        "how many can could i we you do does the a an is are there my our at in for of".split()
    )
    if len(terms) < 2:
        return []
    pattern = (
        r"\b(?:(?:up to|at least|at most|about|over|under|no more than) )?(?:[0-9][0-9,.]*|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve) "
        + re.escape(match[1])
        + r"\b"
    )
    out = []
    for c in context:
        for m in re.finditer(pattern, c.text, re.I):
            claim = cite(c, c.start + m.start(), c.start + m.end(), 0)
            if terms <= set(tokens(claim["quote"])) and not re.search(
                r"\b(?:not|never|no longer)\b", claim["quote"], re.I
            ):
                out.append(claim)
    return out


def decide(q, context, claims, threshold):
    valid = [c for c in explicit_quantity(q, context) if validate_claim(c, context)] + [
        c for c in claims if c["margin"] >= threshold and validate_claim(c, context)
    ]
    if not valid or HOSTILE.search(q):
        return dict(text=OUT, claims=[], abstained=True, reason="insufficient support")
    chosen = [valid[0]]
    # Surface plausible disagreements verbatim. Never adjudicate by upload order.
    multiple = bool(
        re.search(r"\b(both|two|respectively|compare|codes|differences?)\b", q, re.I)
    )
    for other in valid[1:]:
        if (
            other["document"] == chosen[0]["document"]
            or other["text"].casefold() == chosen[0]["text"].casefold()
        ):
            continue
        if multiple or (
            other["margin"] >= max(2, chosen[0]["margin"] - 2)
            and re.search(r"\d", other["text"])
            and re.search(r"\d", chosen[0]["text"])
        ):
            chosen.append(other)
            break
    return dict(
        text=" · ".join(c["text"] for c in chosen),
        claims=chosen,
        abstained=False,
        reason="compare sources" if len(chosen) > 1 else "extracted",
    )


def answer(q, context, threshold, provider=None):
    t = perf_counter()
    candidates, total = (provider or Reader()).candidates(q, context)
    result = decide(q, context, candidates, threshold)
    result.update(
        input_tokens=total,
        output_tokens=len(encode("qa", result["text"], special=False)),
        best_margin=candidates[0]["margin"] if candidates else None,
        reader_ms=1000 * (perf_counter() - t),
    )
    return result


def ask(db, q, mode="bm25", threshold=0):
    if not db:
        return dict(text=UPLOAD, claims=[], abstained=False, reason="empty")
    if not 0 < len(q.strip()) <= 500 or len(encode("qa", q)) > 128:
        raise ValueError("Use a shorter, non-empty question.")
    t = perf_counter()
    hits, ms = db.search(q, mode)
    packed, n = pack(hits, db.cfg)
    result = answer(q, packed, threshold)
    result.update(
        ms=ms,
        evidence_tokens=n,
        top_score=hits[0][1] if hits else None,
        total_ms=1000 * (perf_counter() - t),
    )
    return result
